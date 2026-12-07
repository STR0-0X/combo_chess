import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
CFG = {'pawn_mines':0,'pawn_chain':3,'rook_penetration':1,'bishop_min_range':3,
       'friendly_fire_cost':2,'respawns_per_turn':1,'promote_to':'Q',
       'cost':{'P':2,'N':3,'B':3,'R':4,'Q':6}}
blank=lambda:[[None]*8 for _ in range(8)]
S=lambda sq:(8-int(sq[1]),"abcdefgh".index(sq[0]))
def put(b,sq,p): b[S(sq)[0]][S(sq)[1]]=p
nm=lambda L: sorted(cc.sq_name(*x) for x in L)

# 1. pawn chain cannot step into the dome, but CAN take the guard outside it
g=cc.Game(CFG); g.board=blank()
put(g.board,'d4','wP'); put(g.board,'h1','wK')
put(g.board,'g7','bK')                     # dome = f6..h8
put(g.board,'e5','bP'); put(g.board,'f6','bR'); put(g.board,'d6','bR')
g.turn='w'
g.apply(S('d4'), S('e5'))
assert g.chain, "chain should be live"
q,caps = cc.gen_moves(g.board, g.mines, *S('e5'), CFG, 'pawn')
print("pawn chain options from e5:", nm(caps) or "none")
assert S('f6') not in caps, "f6 is inside the dome - chain must stop"
assert S('d6') in caps, "d6 is outside the dome - still fair game"

# 2. the FIRST capture may still enter the dome (direct attacks break through)
g2=cc.Game(CFG); g2.board=blank()
put(g2.board,'e5','wP'); put(g2.board,'h1','wK')
put(g2.board,'g7','bK'); put(g2.board,'f6','bR')
g2.turn='w'
q,caps = cc.gen_moves(g2.board, g2.mines, *S('e5'), CFG)
assert S('f6') in caps, "a direct attack must still break the shield wall"
print("direct attack into the dome: still legal")

# 3. knight cannot vault into the dome as its second action
g3=cc.Game(CFG); g3.board=blank()
put(g3.board,'d4','wN'); put(g3.board,'h1','wK')
put(g3.board,'g6','bK')                    # dome = f5..h7
put(g3.board,'e6','bP'); put(g3.board,'g5','bR'); put(g3.board,'c5','bR')
g3.turn='w'
g3.apply(S('d4'), S('e6'))
assert g3.chain
q,caps = cc.gen_moves(g3.board, g3.mines, *S('e6'), CFG, 'knight')
print("knight vault options:", "caps", nm(caps), "| escapes", nm(q))
assert S('g5') not in caps, "second kill inside the dome must be blocked"
assert S('c5') in caps, "a second kill outside the dome is still fine"
assert not any(cc.sq_name(*d) in ('f5','g5','h5','f7','g7','h7','f6','h6') for d in q|caps), \
    "no chain action of any kind may land inside the dome"

# 4. a chain that STARTS inside the dome keeps going inside it
g4=cc.Game(CFG); g4.board=blank()
put(g4.board,'f5','wP'); put(g4.board,'h1','wK')
put(g4.board,'g4','bK')                    # dome = f3..h5, pawn is inside
put(g4.board,'g6','bP'); put(g4.board,'h7','bP')
g4.turn='w'
q,caps = cc.gen_moves(g4.board, g4.mines,*S('f5'),CFG)
assert S('g6') in caps
g4.apply(S('f5'),S('g6'))
q,caps = cc.gen_moves(g4.board, g4.mines,*S('g6'),CFG,'pawn')
print("chain from inside the dome continues:", nm(caps))
print("\nCHAIN vs FORTRESS TESTS PASSED")
