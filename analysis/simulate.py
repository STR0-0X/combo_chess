#!/usr/bin/env python3
"""Self-play analytics for Combo Chess.

Two agents:
  random  - uniform legal play. A bad player, but a good detector of
            non-termination and of abilities that never fire.
  greedy  - always takes the capture with the best immediate material swing,
            counting collateral and penalising friendly fire. Reveals which
            pieces dominate when someone is actually trying.

Usage:  python3 simulate.py [games] [ply_cap]
"""

import random
import sys
from collections import Counter, defaultdict

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
import copy

PLY_CAP = 400

DEFAULT_CFG = {
    'revivals': 1,
    'respawn_surcharge': 0,
    'rook_beam_range': 0,
    'pawn_chain': 3,
    'rook_penetration': 1,
    'rook_beam_range': 4,
    'bishop_min_range': 2,
    'bishop_blast_range': 3,
    'friendly_fire_cost': 2,
    'respawns_per_turn': 1,
    'promote_to': 'Q',
    'cost': {'P': 2, 'N': 3, 'B': 3, 'R': 4, 'Q': 6},
}


def piece_squares(board, color):
    return [(r, c) for r in range(8) for c in range(8)
            if board[r][c] and board[r][c][0] == color]


def material(board, color):
    return sum(cc.VALUE[board[r][c][1]]
               for r in range(8) for c in range(8)
               if board[r][c] and board[r][c][0] == color)


def gain_of(game, src, dst):
    """Immediate material swing of a capture, collateral included."""
    b = game.board
    mover = b[src[0]][src[1]]
    tgt = b[dst[0]][dst[1]]
    if tgt is None:
        return 0
    if tgt[0] == mover[0]:
        total = -cc.VALUE[tgt[1]] * 1.5      # sacrificing your own piece
    else:
        total = 999 if tgt[1] == 'K' else cc.VALUE[tgt[1]]
    for (r, c) in cc.collateral_for(b, src, dst, game.cfg):
        v = b[r][c]
        if v[0] == mover[0]:
            total -= cc.VALUE[v[1]] * 1.5      # friendly fire hurts extra
        else:
            total += cc.VALUE[v[1]]
    return total


def all_moves(game, color, include_self_fire=True):
    """Self-fire moves (shooting your own piece) are legal but suicidal at
    random, so the agents only consider them when they actually score well."""
    out = []
    for src in piece_squares(game.board, color):
        q, caps = cc.gen_moves(game.board, *src, game.cfg)
        for d in q:
            out.append((src, d, False))
        for d in caps:
            own = game.board[d[0]][d[1]][0] == color
            if own and not include_self_fire:
                continue
            out.append((src, d, True))
    return out


def do_respawn(game, agent, rng, st):
    pool = sorted(set(game.dead[game.turn]),
                  key=lambda e: 'PNBRQ'.index(e[0]),
                  reverse=(agent == 'greedy'))
    opts = [k for k in pool if game.can_respawn(k)]
    sqs = list(game.respawn_squares())
    if not opts or not sqs:
        return
    if agent == 'random' and rng.random() < 0.5:
        return
    k = opts[0] if agent == 'greedy' else rng.choice(opts)
    game.respawn(k, *rng.choice(sqs))
    st['respawns'][k[0]] += 1
    st['respawn_total'] += 1


def take_turn(game, agent, rng, st):
    color = game.turn
    k0 = game.score[color]['kills']

    do_respawn(game, agent, rng, st)

    moves = all_moves(game, color)
    sane = all_moves(game, color, include_self_fire=False)
    if not moves:
        st['no_moves'] += 1
        game.end_turn()
        return

    if agent == 'greedy':
        caps = [m for m in moves if m[2]]
        scored = [(gain_of(game, m[0], m[1]), m) for m in caps]
        best = max((s for s, _ in scored), default=0)
        if best > 0:
            pick = rng.choice([m for s, m in scored if s == best])
            if game.board[pick[1][0]][pick[1][1]][0] == color:
                st['self_fire'] += 1
        else:
            pick = rng.choice(sane or moves)
    else:
        pick = rng.choice(sane or moves)

    src, dst, was_cap = pick
    kind = game.board[src[0]][src[1]][1]
    if was_cap:
        st['opens'][kind] += 1
    game.apply(src, dst)

    guard = 0
    while game.chain and not game.winner and guard < 12:
        guard += 1
        sq = game.chain['sq']
        mode = game.chain['mode']
        q, caps = cc.gen_moves(game.board, *sq, game.cfg, mode)

        if mode == 'pawn':
            if not caps:
                game.end_turn()
                break
            if agent == 'random' and rng.random() < 0.25:
                game.end_turn()
                break
            d = (max(caps, key=lambda d: gain_of(game, sq, d))
                 if agent == 'greedy' else rng.choice(list(caps)))
            st['pawn_chain_step'] += 1
            game.apply(sq, d)
        else:
            best = max((gain_of(game, sq, d) for d in caps), default=0)
            take = bool(caps) and (best > 0 if agent == 'greedy'
                                   else rng.random() < 0.5)
            if take:
                d = (max(caps, key=lambda d: gain_of(game, sq, d))
                     if agent == 'greedy' else rng.choice(list(caps)))
                st['knight_second_kill'] += 1
                game.apply(sq, d)
            elif q:
                st['knight_escape'] += 1
                game.apply(sq, rng.choice(list(q)))
            else:
                game.end_turn()

    got = game.score[color]['kills'] - k0
    if was_cap:
        st['kills_by'][kind] += got
    if got:
        st['turn_kill_hist'][min(got, 6)] += 1


def play(agent, seed, cfg):
    rng = random.Random(seed)
    game = cc.Game(cfg)
    st = {
        'respawns': Counter(), 'respawn_total': 0,
        'opens': Counter(), 'kills_by': Counter(),
        'turn_kill_hist': Counter(),
        'knight_second_kill': 0, 'knight_escape': 0,
        'pawn_chain_step': 0, 'no_moves': 0, 'self_fire': 0,
    }
    plies = 0
    while game.winner is None and plies < PLY_CAP:
        take_turn(game, agent, rng, st)
        plies += 1
    st['plies'] = plies
    st['winner'] = game.winner
    st['timeout'] = game.winner is None
    st['ff'] = game.score['w']['ff'] + game.score['b']['ff']
    st['mat_w'] = material(game.board, 'w')
    st['mat_b'] = material(game.board, 'b')
    st['cp_w'] = game.cp['w']
    st['cp_b'] = game.cp['b']
    st['best_w'] = game.score['w']['best']
    st['best_b'] = game.score['b']['best']
    return st


def run(agent, n, cfg, label=None):
    agg = {
        'respawns': Counter(), 'opens': Counter(), 'kills_by': Counter(),
        'turn_kill_hist': Counter(),
    }
    plies, wins, timeouts = [], Counter(), 0
    ff = ksk = kesc = pcs = resp = sf = 0
    mats, bests = [], []
    for i in range(n):
        st = play(agent, i, cfg)
        for k in agg:
            agg[k].update(st[k])
        plies.append(st['plies'])
        wins[st['winner']] += 1
        timeouts += st['timeout']
        ff += st['ff']
        ksk += st['knight_second_kill']
        kesc += st['knight_escape']
        pcs += st['pawn_chain_step']
        resp += st['respawn_total']
        sf += st['self_fire']
        mats.append(st['mat_w'] + st['mat_b'])
        bests.append(max(st['best_w'], st['best_b']))

    print(f"\n=== {label or agent}   {n} games ===")
    print(f"  turns/game      {sum(plies)/n:6.1f}   "
          f"(median {sorted(plies)[n//2]}, cap {PLY_CAP})")
    print(f"  unfinished      {timeouts/n:6.1%}")
    dec = n - timeouts
    if dec:
        print(f"  white wins      {wins['w']/dec:6.1%}  of decided games")
    print(f"  respawns/game   {resp/n:6.2f}")
    print(f"  friendly fire   {ff/n:6.2f} per game "
          f"({sf/n:.2f} deliberate self-fire shots)")
    print(f"  material left   {sum(mats)/n:6.1f} of 62 at end")
    print(f"  best turn       {sum(bests)/n:6.2f} kills (avg of each game's max)")

    tot = sum(agg['kills_by'].values()) or 1
    print("\n  kills by the piece that started the turn")
    for k in ['P', 'N', 'B', 'R', 'Q', 'K']:
        kills = agg['kills_by'][k]
        opens = agg['opens'][k]
        per = kills / opens if opens else 0
        print(f"    {cc.NAME[k]:7} {kills/n:6.2f}/game  "
              f"{kills/tot:5.1%} of kills   {per:.2f} kills per attack")

    print(f"\n  knight: {ksk/n:.2f} double kills vs {kesc/n:.2f} escapes per game")
    print(f"  pawn:   {pcs/n:.2f} chain steps per game")
    h = agg['turn_kill_hist']
    tt = sum(h.values()) or 1
    print("  turns by kill count  " + "  ".join(
        f"{i}{'+' if i==6 else ''}:{h[i]/tt:.0%}" for i in range(1, 7)))
    print("  respawns  " + "  ".join(
        f"{cc.NAME[k]}:{agg['respawns'][k]/n:.2f}" for k in 'PNBRQ'))
    return {'plies': sum(plies)/n, 'timeout': timeouts/n,
            'resp': resp/n, 'kills_by': agg['kills_by']}


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 400
    if len(sys.argv) > 2:
        PLY_CAP = int(sys.argv[2])
    import copy
    run('random', n, copy.deepcopy(DEFAULT_CFG))
    run('greedy', n, copy.deepcopy(DEFAULT_CFG))
