import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
CFG = dict(pawn_chain=3,rook_penetration=1,rook_beam_range=0,bishop_min_range=3,
           friendly_fire_cost=2,respawns_per_turn=1,promote_to='Q',
           respawn_surcharge=0,revivals=1,cost={'P':2,'N':3,'B':3,'R':4,'Q':6})
blank=lambda:[[None]*8 for _ in range(8)]
S=lambda sq:(8-int(sq[1]),"abcdefgh".index(sq[0]))
def put(b,sq,p): b[S(sq)[0]][S(sq)[1]]=p
nm=lambda L: sorted(cc.sq_name(*x) for x in L)

# bishop lands INSIDE the dome: shielded tiles live, outside tiles still die.
# black king g5 -> dome f4..h6. bishop c1 -> f4 (inside). blast = g5,e5,g3.
b=blank()
put(b,'c1','wB'); put(b,'h1','wK'); put(b,'g5','bK')
put(b,'f4','bP'); put(b,'e5','bP'); put(b,'g3','bP')
out = cc.bishop_collateral(b,S('c1'),S('f4'),'w')
print("landed inside the dome, blast hits:", nm(out))
assert nm(out)==['e5','g3'], nm(out)   # g5 is the king, e5/g3 are outside f4..h6

# landing outside, splashing in: shielded tile survives
b2=blank()
put(b2,'c1','wB'); put(b2,'h1','wK'); put(b2,'f6','bK')   # dome e5..g7
put(b2,'e3','bP'); put(b2,'d4','bP'); put(b2,'f4','bP'); put(b2,'f2','bP')
# c1 -> f4 is blocked by d4; use a clean line instead: h1 is king, use a3->d6? keep simple
b3=blank()
put(b3,'a1','wB'); put(b3,'h1','wK'); put(b3,'e6','bK')   # dome d5..f7
put(b3,'d4','bP'); put(b3,'e5','bP'); put(b3,'c5','bP'); put(b3,'e3','bP')
out = cc.bishop_collateral(b3,S('a1'),S('d4'),'w')
print("splashing into a dome edge:", nm(out))
assert 'e5' not in nm(out), "e5 is inside the dome and must survive"
assert 'e3' in nm(out), "e3 is outside and must die"
print("\nBISHOP-vs-DOME TESTS PASSED")
