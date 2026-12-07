import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
CFG = dict(pawn_chain=3,rook_penetration=1,rook_beam_range=0,
           bishop_min_range=1,bishop_blast_range=3,
           friendly_fire_cost=2,respawns_per_turn=1,promote_to='Q',
           respawn_surcharge=0,revivals=1,cost={'P':2,'N':3,'B':3,'R':4,'Q':6})
blank=lambda:[[None]*8 for _ in range(8)]
S=lambda sq:(8-int(sq[1]),"abcdefgh".index(sq[0]))
def put(b,sq,p): b[S(sq)[0]][S(sq)[1]]=p
nm=lambda L: sorted(cc.sq_name(*x) for x in L)

# adjacent capture is now legal, and does NOT explode
b=blank(); put(b,'c1','wB'); put(b,'h1','wK'); put(b,'h8','bK')
put(b,'d2','bP'); put(b,'e3','bP'); put(b,'c3','bP')
q,caps=cc.gen_moves(b,{},*S('c1'),CFG)
assert S('d2') in caps, "the Bishop can now defend itself"
print("adjacent capture legal:", nm(caps))
print("  blast at range 1:", nm(cc.collateral_for(b,S('c1'),S('d2'),CFG)) or "NONE")
assert cc.collateral_for(b,S('c1'),S('d2'),CFG)==[]

# range 2 - still no blast
b2=blank(); put(b2,'c1','wB'); put(b2,'h1','wK'); put(b2,'h8','bK')
put(b2,'e3','bP'); put(b2,'f4','bP'); put(b2,'d4','bP')
print("  blast at range 2:", nm(cc.collateral_for(b2,S('c1'),S('e3'),CFG)) or "NONE")
assert cc.collateral_for(b2,S('c1'),S('e3'),CFG)==[]

# range 3 - detonates
b3=blank(); put(b3,'c1','wB'); put(b3,'h1','wK'); put(b3,'h8','bK')
put(b3,'f4','bP'); put(b3,'g5','bP'); put(b3,'e5','bP'); put(b3,'g3','bP')
print("  blast at range 3:", nm(cc.collateral_for(b3,S('c1'),S('f4'),CFG)))
assert nm(cc.collateral_for(b3,S('c1'),S('f4'),CFG))==['e5','g3','g5']
print("\nNEW BISHOP TESTS PASSED")
