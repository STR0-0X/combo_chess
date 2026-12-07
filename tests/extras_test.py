import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
CFG = dict(pawn_chain=3,rook_penetration=1,rook_beam_range=0,
           bishop_min_range=2,bishop_blast_range=3,
           friendly_fire_cost=2,respawns_per_turn=1,promote_to='Q',
           respawn_surcharge=0,revivals=1,cost={'P':2,'N':3,'B':3,'R':4,'Q':6})
blank=lambda:[[None]*8 for _ in range(8)]
S=lambda sq:(8-int(sq[1]),"abcdefgh".index(sq[0]))
def put(b,sq,p): b[S(sq)[0]][S(sq)[1]]=p
nm=lambda L: sorted(cc.sq_name(*x) for x in L)
def G(pieces,turn='w'):
    g=cc.Game(CFG); g.board=blank()
    for sq,p in pieces: put(g.board,sq,p)
    g.turn=turn; return g

# --- castling ---
g=G([('e1','wK'),('h1','wR'),('a1','wR'),('e8','bK')])
q,_=cc.gen_moves(g.board, g.mines,*S('e1'),CFG,rights=g.rights)
print("castle targets:", nm(q & {S('g1'),S('c1')}))
assert S('g1') in q and S('c1') in q
g.apply(S('e1'),S('g1'))
print("O-O ->", g.log[-1], "| K:", g.board[7][6], "R:", g.board[7][5])
assert g.board[7][6]=='wK' and g.board[7][5]=='wR'
assert not g.rights['wK'] and not g.rights['wQ']

# cannot castle out of check
g=G([('e1','wK'),('h1','wR'),('e5','bR'),('a8','bK')])
q,_=cc.gen_moves(g.board, g.mines,*S('e1'),CFG,rights=g.rights)
assert S('g1') not in q; print("castling out of check: blocked")

# cannot castle through an attacked square
g=G([('e1','wK'),('h1','wR'),('f5','bR'),('a8','bK')])
q,_=cc.gen_moves(g.board, g.mines,*S('e1'),CFG,rights=g.rights)
assert S('g1') not in q; print("castling through attack: blocked")

# a respawned rook cannot castle
g=G([('e1','wK'),('e8','bK')]); put(g.board,'h1','wRx')
q,_=cc.gen_moves(g.board, g.mines,*S('e1'),CFG,rights=g.rights)
assert S('g1') not in q; print("respawned rook: cannot castle")

# --- en passant ---
g=G([('e1','wK'),('e8','bK'),('d2','wP'),('c4','bP')])
g.apply(S('d2'),S('d4'))
print("ep square after d2-d4:", cc.sq_name(*g.ep))
assert g.ep==S('d3')
g.turn='b'
q,caps=cc.gen_moves(g.board, g.mines,*S('c4'),CFG,ep=g.ep)
assert S('d3') in caps
g.apply(S('c4'),S('d3'))
print("ep capture ->", g.log[-1], "| d4 now:", g.board[4][3])
assert g.board[4][3] is None and g.board[5][3]=='bP'
assert g.dead['w']==['P']

# --- insufficient material ---
g=G([('e1','wK'),('e8','bK')]); assert g.insufficient_material()
print("K vs K -> draw")
g=G([('e1','wK'),('b1','wN'),('e8','bK')]); assert g.insufficient_material()
print("K+N vs K -> draw")
g=G([('e1','wK'),('b1','wR'),('e8','bK')]); assert not g.insufficient_material()
print("K+R vs K -> NOT a draw (rook can mate)")
g=G([('e1','wK'),('e8','bK')]); g.dead['w']=['Q']; g.cp['w']=6
assert not g.insufficient_material()
print("K vs K but a Queen is affordable -> NOT a draw")
print("\nCASTLING / EP / DRAW TESTS PASSED")
