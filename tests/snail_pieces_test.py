"""Snail mode must be the FULL game - every modified ability still live."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
CFG = dict(pawn_mines=0,pawn_chain=3,rook_penetration=1,rook_beam_range=0,bishop_min_range=2,
           bishop_blast_range=3,friendly_fire_cost=2,respawns_per_turn=1,
           promote_to='Q',respawn_surcharge=0,revivals=1,snail_period=2,
           snail_grace=10,cost={'P':2,'N':3,'B':3,'R':4,'Q':6})
S=lambda sq:(8-int(sq[1]),"abcdefgh".index(sq[0]))
blank=lambda:[[None]*8 for _ in range(8)]
def put(b,sq,p): b[S(sq)[0]][S(sq)[1]]=p
def G(pieces,turn='w'):
    g=cc.Game(CFG); g.board=blank(); g.snails_out=True
    for sq,p in pieces: put(g.board,sq,p)
    g.turn=turn; return g
nm=lambda L: sorted(cc.sq_name(*x) for x in L)

# pawn overrun
g=G([('e1','wK'),('a8','bK'),('a5','sw'),('h4','sb'),
     ('d4','wP'),('e5','bP'),('f6','bP'),('g7','bP')])
g.apply(S('d4'),S('e5')); g.apply(S('e5'),S('f6')); g.apply(S('f6'),S('g7'))
assert g.score['w']['kills']==3; print("  pawn 3-kill overrun: works")

# rook beam + penetration
g=G([('e1','wK'),('h8','bK'),('a5','sw'),
     ('a1','wR'),('a3','bP'),('a4','bN')])
g.apply(S('a1'),S('a3'))
assert g.score['w']['kills']==2; print("  rook beam with penetration: works")

# bishop blast
g=G([('e1','wK'),('a8','bK'),('h4','sb'),
     ('c1','wB'),('f4','bP'),('g5','bR'),('e5','bN'),('g3','bP')])
g.apply(S('c1'),S('f4'))
assert g.score['w']['kills']==4; print("  bishop 4-kill blast: works")

# self-fire: your own piece earns and costs nothing
g=G([('e1','wK'),('h8','bK'),('a1','wR'),('a3','wP'),('a4','bQ')])
g.apply(S('a1'),S('a3'))
assert g.cp['w']==1 and g.dead['w']==['P']; print("  deliberate self-fire: works")

# CP economy + respawn + one life
g=G([('e1','wK'),('h8','bK')]); g.cp['w']=6; g.dead['w']=['Q']; g.turn='w'
g.respawn('Q',*S('d1'))
assert g.board[7][3]=='wQx' and g.cp['w']==0; print("  respawn, tagged one-life: works")

# fortress zone still blocks beams
g=G([('e1','wK'),('a7','bK'),('a1','wR'),('a3','bP'),('a5','bP'),('a6','bP')])
assert nm(cc.rook_collateral(g.board,S('a1'),S('a3'),'w',3))==['a5']
print("  fortress zone still blocks: works")

# check / checkmate still apply
g=G([('h1','wK'),('g2','wP'),('h2','wP'),('a1','bR'),('a8','bK')])
assert cc.status(g,'w')=='checkmate'; print("  checkmate still ends it: works")

# castling still legal
g=G([('e1','wK'),('h1','wR'),('e8','bK')])
q,_=cc.gen_moves(g.board, g.mines,*S('e1'),CFG,rights=g.rights)
assert S('g1') in q; print("  castling: works")

# and the snail is still untouchable
g=G([('e1','wK'),('e8','bK'),('d4','sw'),('d1','wR')])
q,caps=cc.gen_moves(g.board, g.mines,*S('d1'),CFG)
assert S('d4') not in caps; print("  snail still uncapturable: works")
print("\nSNAIL MODE RUNS THE FULL MODIFIED RULESET")
