"""Does sudden death fix the games that used to run to the cap?"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc, random
import copy
BASE = dict(pawn_chain=3,rook_penetration=1,rook_beam_range=0,bishop_min_range=2,
            bishop_blast_range=3,friendly_fire_cost=2,respawns_per_turn=1,
            promote_to='Q',respawn_surcharge=0,revivals=1,snail_period=2,snail_accel=0,
            snail_grace=10,sudden_death_ply=80,cost={'P':2,'N':3,'B':3,'R':4,'Q':6})
CAP = 400

def play(seed, sd):
    random.seed(seed)
    cfg=copy.deepcopy(BASE); cfg['sudden_death_ply']=sd
    g=cc.Game(cfg)
    for _ in range(CAP):
        if g.winner or g.draw_reason: break
        st=cc.status(g,g.turn)
        if st=='checkmate': g.winner=cc.opp(g.turn); break
        if st=='stalemate': g.draw_reason='stalemate'; break
        if g.plies >= CAP - 1: break
        cc.bot_respawn(g)
        legal=cc.legal_moves(g,g.turn)
        if not legal:
            g.draw_reason = g.draw_reason or 'no legal move'; break
        m=cc.bot_pick(g,'careful',legal)
        if m is None: break
        g.apply(*m); cc.finish_chain(g)
        if g.snails_out and g.snail_clock>=g.snail_period():
            g.snail_clock=0; g.advance_snails()
    how = ('snail' if any('SNAIL REACHES' in l for l in g.log)
           else 'checkmate' if g.winner else g.draw_reason or 'ran to cap')
    return how, g.plies

N=8
for sd in (0, 60, 80, 120):
    rows=[play(s,sd) for s in range(N)]
    from collections import Counter
    c=Counter(h for h,_ in rows)
    avg=sum(p for _,p in rows)//N
    label = "sudden death OFF" if sd==0 else f"snails at ply {sd}"
    print(f"  {label:20} avg {avg:3} plies | " +
          "  ".join(f"{k}:{v}" for k,v in c.most_common()))
print("\nSUDDEN DEATH MEASURED")
