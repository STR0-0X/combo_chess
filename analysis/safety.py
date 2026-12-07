"""Greedy + 1-ply king safety: never leave your king takeable next turn."""
import copy, random
from collections import Counter
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc, simulate as S

def king_hangs(game, color):
    """Can the opponent capture `color`'s king right now?"""
    for src in S.piece_squares(game.board, cc.opp(color)):
        _, caps = cc.gen_moves(game.board, *src, game.cfg)
        for d in caps:
            if game.board[d[0]][d[1]] == color + 'K':
                return True
    return False

def safe_turn(game, rng, st):
    color = game.turn
    k0 = game.score[color]['kills']
    S.do_respawn(game, 'greedy', rng, st)
    moves = S.all_moves(game, color)
    if not moves:
        game.end_turn(); return
    caps = [m for m in moves if m[2]]
    scored = sorted(((S.gain_of(game, m[0], m[1]), m) for m in caps),
                    key=lambda t: -t[0])
    good = [m for g, m in scored if g > 0]
    bad = [m for g, m in scored if g <= 0]
    quiet = [m for m in moves if not m[2]]
    rng.shuffle(quiet)
    order = good + quiet + bad          # never sacrifice before moving
    pick = None
    for cand in order[:24]:
        snap = game.snapshot()
        game.apply(cand[0], cand[1])
        while game.chain and not game.winner:
            sq, mode = game.chain['sq'], game.chain['mode']
            q, cp2 = cc.gen_moves(game.board, *sq, game.cfg, mode)
            if cp2: game.apply(sq, max(cp2, key=lambda d: S.gain_of(game, sq, d)))
            elif mode == 'knight' and q: game.apply(sq, rng.choice(list(q)))
            else: game.end_turn()
        won = game.winner == color
        hangs = king_hangs(game, color)
        game.restore(snap)
        if won or not hangs:
            pick = cand; break
    if pick is None:
        pick = order[0]
    kind = game.board[pick[0][0]][pick[0][1]][1]
    if pick[2]: st['opens'][kind] += 1
    game.apply(pick[0], pick[1])
    while game.chain and not game.winner:
        sq, mode = game.chain['sq'], game.chain['mode']
        q, cp2 = cc.gen_moves(game.board, *sq, game.cfg, mode)
        if cp2:
            st['pawn_chain_step' if mode=='pawn' else 'knight_second_kill'] += 1
            game.apply(sq, max(cp2, key=lambda d: S.gain_of(game, sq, d)))
        elif mode == 'knight' and q:
            st['knight_escape'] += 1; game.apply(sq, rng.choice(list(q)))
        else:
            game.end_turn()
    got = game.score[color]['kills'] - k0
    if pick[2]: st['kills_by'][kind] += got
    if got: st['turn_kill_hist'][min(got,6)] += 1

import os
CFG_IN_USE = copy.deepcopy(S.DEFAULT_CFG)
if os.environ.get('VANILLA'):
    import control
    CFG_IN_USE = copy.deepcopy(control.VANILLA)
    print("*** CONTROL RUN: all Combo Chess abilities disabled ***")
N = int(os.environ.get('N', 40))
CAP = 400
agg=Counter(); opens=Counter(); hist=Counter(); reasons=Counter()
plies=[]; mats=[]; resp=[]; wins=Counter(); to=0; best=[]; kesc=0; pcs=0
for i in range(N):
    rng = random.Random(i)
    g = cc.Game(copy.deepcopy(CFG_IN_USE))
    st = {'respawns':Counter(),'respawn_total':0,'opens':Counter(),
          'kills_by':Counter(),'turn_kill_hist':Counter(),
          'knight_second_kill':0,'knight_escape':0,'pawn_chain_step':0,'no_moves':0}
    p=0; reason=None
    while g.winner is None and p < CAP:
        safe_turn(g, rng, st); p+=1
        if g.draw_reason:
            reason='repetition'; break
        st2 = cc.status(g, g.turn)
        if st2=='checkmate':
            g.winner = cc.opp(g.turn); reason='checkmate'; break
        if st2=='stalemate':
            reason='stalemate'; break
        if sum(1 for r in range(8) for c in range(8)
               if g.board[r][c] and g.board[r][c][1]!='K')==0:
            reason='bare kings'; break
    reasons[reason or 'cap']+=1
    plies.append(p); wins[g.winner]+=1; to += (g.winner is None)
    agg.update(st['kills_by']); opens.update(st['opens']); hist.update(st['turn_kill_hist'])
    mats.append(S.material(g.board,'w')+S.material(g.board,'b'))
    resp.append(st['respawn_total']); kesc+=st['knight_escape']; pcs+=st['pawn_chain_step']
    best.append(max(g.score['w']['best'], g.score['b']['best']))

tot=sum(agg.values()) or 1; th=sum(hist.values()) or 1
print(f"=== greedy + king safety, {N} games ===")
print(f"  turns/game     {sum(plies)/N:6.1f}  (median {sorted(plies)[N//2]})")
print(f"  unfinished     {to/N:6.1%}   (hit the {CAP}-ply cap)")
print(f"  material left  {sum(mats)/N:6.1f} of 62")
print(f"  respawns/game  {sum(resp)/N:6.2f}")
print(f"  best turn      {sum(best)/N:6.2f} kills")
print("  kill share  " + "  ".join(f"{cc.NAME[k]}:{agg[k]/tot:.0%}" for k in 'PNBRQK'))
print("  turns by kills  " + "  ".join(f"{i}:{hist[i]/th:.0%}" for i in range(1,7)))
print("  ended by     " + "  ".join(f"{k}:{v/N:.0%}" for k,v in reasons.most_common()))
print(f"  knight escapes/game {kesc/N:.2f}   pawn chain steps/game {pcs/N:.2f}")
