"""Self-play for Combo Chess: play games, then compare with normal chess.

    python cluster/selfplay.py play --games 25 --out results.jsonl
    python cluster/selfplay.py report results.jsonl

Every seed is played twice, once under each ruleset:
    combo    the live rules, read from bridge.DEFAULT_CFG so they cannot drift
    vanilla  the same bot with every Combo Chess ability switched off

One finished game is one line of JSON. On Kubernetes each pod gets its own
JOB_COMPLETION_INDEX, and that picks its seeds, so no two pods play the same
games.
"""

import argparse
import json
import math
import multiprocessing
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import engine as cc
from bridge import DEFAULT_CFG

PIECES = 'PNBRQK'
PLY_CAP = 400          # vanilla has no snails, so something must end the game


def combo_cfg():
    cfg = dict(DEFAULT_CFG)
    cfg['cost'] = dict(DEFAULT_CFG['cost'])
    return cfg


def vanilla_cfg():
    cfg = combo_cfg()
    cfg.update(pawn_mines=0, pawn_chain=1, rook_penetration=0,
               bishop_min_range=1, bishop_blast_range=99,
               respawns_per_turn=0, revivals=0, sudden_death_ply=0)
    return cfg


class VanillaGame(cc.Game):
    """No setting turns off the knight's second jump, so close it here."""

    def apply(self, src, dst):
        super().apply(src, dst)
        if self.chain and not self.winner:
            self.end_turn()


def moves_for(game, ruleset):
    legal = cc.legal_moves(game, game.turn)
    if ruleset == 'vanilla':       # nor one for shooting your own pieces
        legal = [(s, d) for s, d in legal
                 if not (game.board[d[0]][d[1]] or ' ').startswith(game.turn)]
    return legal


def respawn(game):
    """engine.bot_respawn, but ties are broken by the seed. The engine's own
    tie-break follows Python's string hashing, which changes on every run."""
    kinds = [k for k in sorted(set(game.dead[game.turn])) if game.can_respawn(k)]
    squares = sorted(game.respawn_squares())
    if not kinds or not squares:
        return 0
    random.shuffle(kinds)
    kind = max(kinds, key=lambda k: cc.VALUE[k[0]])
    game.respawn(kind, *random.choice(squares))
    return 1


def play(ruleset, seed, level):
    random.seed(seed)
    game = cc.Game(combo_cfg()) if ruleset == 'combo' else VanillaGame(vanilla_cfg())
    kills, respawns, end = Counter(), 0, None

    while end is None:
        color = game.turn
        game.log = []              # snapshots copy the log; keep it short
        if not moves_for(game, ruleset):
            blocks = cc.blocking_respawns(game, color)
            if blocks:             # only a respawn stops this mate
                kind, sq = random.choice(blocks)
                game.respawn(kind, *sq)
                respawns += 1
            elif cc.pinned_out(game, color):
                game.end_turn()    # mined shut: the turn passes
                continue
            elif cc.in_check(game.board, game.mines, game.cfg, color):
                game.winner, end = cc.opp(color), 'checkmate'
                break
            else:
                end = 'stalemate'
                break
        else:
            respawns += respawn(game)

        legal = moves_for(game, ruleset)
        if not legal:
            game.end_turn()
            continue
        src, dst = cc.bot_pick(game, level, legal)
        kind = game.board[src[0]][src[1]][1]
        before = game.score[color]['kills']
        game.apply(src, dst)
        cc.finish_chain(game, greedy=(level != 'random'))
        kills[kind] += game.score[color]['kills'] - before

        if game.snails_out and game.snail_clock >= game.snail_period() \
                and not game.winner and not game.draw_reason:
            game.snail_clock = 0
            game.advance_snails()
            if game.winner:
                end = 'snail'
        if end is None:
            if game.winner:        # snails can also land on a king as they arrive
                shot = any(v[1] == 'K' for _, _, v in game.last_deaths)
                end = 'king taken' if shot else 'snail'
            elif game.draw_reason:
                end = game.draw_reason
            elif game.plies >= PLY_CAP:
                end = 'move limit'

    return {'ruleset': ruleset, 'seed': seed, 'level': level, 'end': end,
            'winner': game.winner, 'plies': game.plies, 'respawns': respawns,
            'kills': {k: kills[k] for k in PIECES}}


def _job(args):
    return play(*args)


def cmd_play(a):
    index = int(os.environ.get('JOB_COMPLETION_INDEX', a.index))
    seeds = range(index * a.games, (index + 1) * a.games)
    jobs = [(r, s, a.level) for s in seeds for r in ('combo', 'vanilla')]
    out = open(a.out, 'w', encoding='utf-8') if a.out else sys.stdout
    if a.workers > 1:
        with multiprocessing.Pool(a.workers) as pool:
            for row in pool.imap_unordered(_job, jobs):
                print(json.dumps(row), file=out, flush=True)
    else:
        for job in jobs:
            print(json.dumps(_job(job)), file=out, flush=True)
    if a.out:
        out.close()
        print(f"{len(jobs)} games saved to {a.out}")


def load(path):
    raw = open(path, 'rb').read()
    # Windows PowerShell's > writes UTF-16
    enc = 'utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig'
    games = {}
    for line in raw.decode(enc).splitlines():
        if line.startswith('{'):
            g = json.loads(line)
            # a pod that was restarted repeats games: count each one once
            games[g['ruleset'], g['seed'], g['level']] = g
    return list(games.values())


def share(games, piece):
    """Share of all kills, with a 95% margin that treats the GAME as the
    sample (kills inside one game are not independent of each other)."""
    total = sum(sum(g['kills'].values()) for g in games)
    p = sum(g['kills'][piece] for g in games) / total
    err = sum((g['kills'][piece] - p * sum(g['kills'].values())) ** 2 for g in games)
    return p, 1.96 * math.sqrt(err) / total


def cmd_report(a):
    games = load(a.file)
    sets = {r: [g for g in games if g['ruleset'] == r] for r in ('combo', 'vanilla')}
    if not all(sets.values()):
        sys.exit(f"No complete results in {a.file}")
    c, v = sets['combo'], sets['vanilla']
    print(f"Games: {len(c)} combo, {len(v)} vanilla\n")
    print("Share of kills    combo            vanilla          difference")
    for k in PIECES:
        (pc, ec), (pv, ev) = share(c, k), share(v, k)
        diff, margin = pc - pv, math.hypot(ec, ev)
        note = '' if abs(diff) > margin else '   too close to call'
        print(f"  {cc.NAME[k]:8}   {pc:6.1%} +/-{ec:5.1%}   {pv:6.1%} +/-{ev:5.1%}"
              f"   {diff:+6.1%}{note}")
    for name, gs in sets.items():
        n = len(gs)
        wins = Counter(g['winner'] for g in gs)
        ends = Counter(g['end'] for g in gs)
        print(f"\n{name}")
        print(f"  half-moves per game  {sum(g['plies'] for g in gs) / n:.0f}")
        print(f"  respawns per game    {sum(g['respawns'] for g in gs) / n:.1f}")
        print(f"  white / black / draw {wins['w'] / n:.0%} / {wins['b'] / n:.0%} / {wins[None] / n:.0%}")
        print("  endings              " + ", ".join(f"{e} {m}" for e, m in ends.most_common()))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('play')
    p.add_argument('--games', type=int, default=25, help='seeds to play, per ruleset')
    p.add_argument('--index', type=int, default=0, help='which block of seeds')
    p.add_argument('--level', default='careful', choices=['random', 'greedy', 'careful'])
    p.add_argument('--workers', type=int, default=1)
    p.add_argument('--out')
    r = sub.add_parser('report')
    r.add_argument('file')
    a = ap.parse_args()
    cmd_play(a) if a.cmd == 'play' else cmd_report(a)


if __name__ == '__main__':
    main()
