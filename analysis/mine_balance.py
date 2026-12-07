"""Chain pawns vs mine pawns, same agent, same seeds."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc, random
import copy
from collections import Counter
BASE = dict(pawn_chain=3,pawn_mines=3,rook_penetration=1,rook_beam_range=0,
            bishop_min_range=2,bishop_blast_range=3,friendly_fire_cost=2,
            respawns_per_turn=1,promote_to='Q',respawn_surcharge=0,revivals=1,
            snail_period=2,snail_accel=0,sudden_death_ply=160,
            cost={'P':2,'N':3,'B':3,'R':4,'Q':6})

def play(seed, mines):
    random.seed(seed)
    cfg=copy.deepcopy(BASE); cfg['pawn_mines']=mines
    g=cc.Game(cfg)
    g.mine_supply={'w':mines,'b':mines}
    laid=trig=0
    for _ in range(420):
        if g.winner or g.draw_reason: break
        st=cc.status(g,g.turn)
        if st=='checkmate': g.winner=cc.opp(g.turn); break
        if st=='stalemate': g.draw_reason='stalemate'; break
        cc.bot_arm_mine(g,'careful'); cc.bot_respawn(g)
        legal=cc.legal_moves(g,g.turn)
        if not legal: g.draw_reason='no move'; break
        m=cc.bot_pick(g,'careful',legal)
        if m is None: break
        before=len(g.mines); n0=len(g.stunned)
        g.apply(*m); cc.finish_chain(g)
        if len(g.mines)>before: laid+=1
        if len(g.stunned)>n0: trig+=1
        if g.snails_out and g.snail_clock>=g.snail_period():
            g.snail_clock=0; g.advance_snails()
        if g.plies>=419: g.draw_reason='CAP'; break
    how=('snail' if any('SNAIL REACHES' in l for l in g.log)
         else 'checkmate' if g.winner else g.draw_reason)
    return how, g.plies, g.score['w']['kills']+g.score['b']['kills'], laid, trig

N=14
for label, mines in (("chain pawns", 0), ("mine pawns", 3)):
    rows=[play(s,mines) for s in range(N)]
    ends=Counter(r[0] for r in rows)
    print(f"  {label}: avg {sum(r[1] for r in rows)//N:3} plies | "
          f"{sum(r[2] for r in rows)//N:2} kills/game | "
          f"mines laid {sum(r[3] for r in rows)/N:.1f} triggered {sum(r[4] for r in rows)/N:.1f}")
    print(f"      endings: " + "  ".join(f"{k}:{v}" for k,v in ends.most_common()))
