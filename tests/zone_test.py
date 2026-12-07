import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
CFG = {'pawn_chain':3,'rook_penetration':3,'bishop_min_range':3,
       'friendly_fire_cost':2,'respawns_per_turn':1,'promote_to':'Q',
       'cost':{'P':2,'N':3,'B':3,'R':4,'Q':6}}
blank=lambda:[[None]*8 for _ in range(8)]
S=lambda sq:(8-int(sq[1]),"abcdefgh".index(sq[0]))
def put(b,sq,p): b[S(sq)[0]][S(sq)[1]]=p
nm=lambda L: sorted(cc.sq_name(*x) for x in L)

# 1. your own beam is stopped by your OWN king's zone
b=blank()
put(b,'a1','wR'); put(b,'a3','bP'); put(b,'a5','wK')
put(b,'a4','wP'); put(b,'a6','wP'); put(b,'h8','bK')
print("own beam into own zone:", nm(cc.rook_collateral(b,S('a1'),S('a3'),'w',3)) or "blocked")
assert not cc.rook_collateral(b,S('a1'),S('a3'),'w',3)

# 2. a beam that STARTS inside a zone leaves freely
b=blank()
put(b,'a1','wR'); put(b,'b1','wK')            # rook is inside its own zone
put(b,'a3','bP'); put(b,'a4','bP'); put(b,'a5','bP'); put(b,'h8','bK')
out = cc.rook_collateral(b,S('a1'),S('a3'),'w',3)
print("beam leaving its own zone:", nm(out))
assert nm(out)==['a4','a5']

# 3. enemy zone still blocks, as before
b=blank()
put(b,'a1','wR'); put(b,'h1','wK'); put(b,'a7','bK')
put(b,'a3','bP'); put(b,'a5','bP'); put(b,'a6','bP')
print("beam into enemy zone:", nm(cc.rook_collateral(b,S('a1'),S('a3'),'w',3)))
assert nm(cc.rook_collateral(b,S('a1'),S('a3'),'w',3))==['a5']

# 4. bishop blast cannot splash into any zone from outside
b=blank()
put(b,'c1','wB'); put(b,'h1','wK'); put(b,'f6','bK')
put(b,'f4','bP'); put(b,'g5','bP'); put(b,'e5','bP'); put(b,'g3','bP')
out = cc.bishop_collateral(b,S('c1'),S('f4'),'w')
print("blast next to enemy king (e5/g5 shielded):", nm(out))
assert nm(out)==['g3']

# 5. landing inside a zone: the blast still resolves tile by tile
b=blank()
put(b,'c1','wB'); put(b,'h1','wK'); put(b,'g5','bK')
put(b,'f4','bP'); put(b,'e5','bP'); put(b,'g3','bP')
out = cc.bishop_collateral(b,S('c1'),S('f4'),'w')
print("landed inside the zone, unshielded tiles still die:", nm(out))
assert nm(out)==['e5','g3'], nm(out)
print("\nFORTRESS ZONE TESTS PASSED")
