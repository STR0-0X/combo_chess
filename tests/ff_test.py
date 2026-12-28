import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
CFG = {'pawn_chain':3,'rook_penetration':2,'bishop_min_range':3,
       'friendly_fire_cost':2,'respawns_per_turn':1,'promote_to':'Q',
       'cost':{'P':2,'N':3,'B':3,'R':4,'Q':6}}
blank=lambda:[[None]*8 for _ in range(8)]
S=lambda sq:(8-int(sq[1]),"abcdefgh".index(sq[0]))
def put(b,sq,p): b[S(sq)[0]][S(sq)[1]]=p

# rook sacrifices its own pawn to reach the enemy queen behind it
g=cc.Game(CFG); g.board=blank()
put(g.board,'a1','wR'); put(g.board,'h1','wK'); put(g.board,'h8','bK')
put(g.board,'a3','wP'); put(g.board,'a4','bQ'); put(g.board,'a5','bR')
g.turn='w'
q,caps = cc.gen_moves(g.board, g.mines,*S('a1'),CFG)
print("rook targets:", sorted(cc.sq_name(*x) for x in caps))
assert S('a3') in caps, "must be able to shoot its own pawn"
g.apply(S('a1'),S('a3'))
print(" ->", g.log[-1])
print("    CP:", g.cp['w'], "| board a3:", g.board[5][0],
      "a4:", g.board[4][0], "a5:", g.board[3][0])
assert g.board[5][0]=='wR' and g.board[4][0] is None and g.board[3][0] is None
assert g.cp['w'] == 1+1, "two enemy kills; your own piece earns and costs nothing"

# cannot shoot your own KING
g2=cc.Game(CFG); g2.board=blank()
put(g2.board,'a1','wR'); put(g2.board,'a4','wK'); put(g2.board,'h8','bK')
q,caps = cc.gen_moves(g2.board, g2.mines,*S('a1'),CFG)
assert S('a4') not in caps, "must never be able to shoot your own king"
print("own king is not a legal target: ok")

# queen cannot self-fire
g3=cc.Game(CFG); g3.board=blank()
put(g3.board,'d1','wQ'); put(g3.board,'h1','wK'); put(g3.board,'h8','bK')
put(g3.board,'d4','wP')
q,caps = cc.gen_moves(g3.board, g3.mines,*S('d1'),CFG)
assert not caps, "only Rook and Bishop may self-fire"
print("queen cannot self-fire: ok")

# debt locks respawning
g4=cc.Game(CFG); g4.turn='w'; g4.cp['w']=-1; g4.dead['w']=['P']
assert not g4.can_respawn('P')
g4.cp['w']=2
g4.board[7][1]=None
assert g4.can_respawn('P')
print("debt locks the bank: ok")
print("\nFRIENDLY FIRE TESTS PASSED")

# your own beam must never kill your own king
g5=cc.Game(CFG); g5.board=blank()
put(g5.board,'a1','wR'); put(g5.board,'c1','wB'); put(g5.board,'e1','wK')
put(g5.board,'h8','bK')
g5.turn='w'
coll = cc.rook_collateral(g5.board, S('a1'), S('c1'), 'w', 2)
assert not any(g5.board[r][c][1]=='K' for r,c in coll), "own king must survive"
print("own king safe from own beam:", [cc.sq_name(*x) for x in coll] or "no collateral")

# and the enemy king too, even outside his zone
g6=cc.Game(CFG); g6.board=blank()
put(g6.board,'a1','wR'); put(g6.board,'h1','wK')
put(g6.board,'a3','bP'); put(g6.board,'a4','bK')
g6.turn='w'
g6.apply(S('a1'),S('a3'))
assert g6.winner is None and g6.board[4][0]=='bK'
print("enemy king safe from beam: ok")
print("\nKING-SAFETY TESTS PASSED")
