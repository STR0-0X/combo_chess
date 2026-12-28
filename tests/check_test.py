import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
CFG = dict(pawn_chain=3,rook_penetration=1,rook_beam_range=0,bishop_min_range=3,
           friendly_fire_cost=2,respawns_per_turn=1,promote_to='Q',
           cost={'P':2,'N':3,'B':3,'R':4,'Q':6})
blank=lambda:[[None]*8 for _ in range(8)]
S=lambda sq:(8-int(sq[1]),"abcdefgh".index(sq[0]))
def put(b,sq,p): b[S(sq)[0]][S(sq)[1]]=p
def G(pieces, turn='w'):
    g=cc.Game(CFG); g.board=blank()
    for sq,p in pieces: put(g.board,sq,p)
    g.turn=turn; return g

# 1. a Bishop inside min range gives NO check
g=G([('e1','wK'),('d2','bB'),('h8','bK')])
print("bishop adjacent  ->", cc.status(g,'w'))
assert not cc.in_check(g.board, g.mines,CFG,'w')
g=G([('e1','wK'),('b4','bB'),('h8','bK')])
print("bishop at range 3->", cc.status(g,'w'))
assert cc.in_check(g.board, g.mines,CFG,'w')

# 2. the Fortress Zone does NOT stop a check (direct attacks break through)
g=G([('e1','wK'),('d2','wP'),('f2','wP'),('e5','bR'),('h8','bK')])
assert cc.in_check(g.board, g.mines,CFG,'w'), "a rook down the file still checks"
print("rook check through own dome ->", cc.status(g,'w'))

# 3. back-rank mate, by an original Rook or a respawned one
for rook in ('bR','bRx'):
    g=G([('h1','wK'),('g2','wP'),('h2','wP'),('a1',rook),('a8','bK')])
    print("back rank", rook.ljust(3), " ->", cc.status(g,'w'))
    assert cc.status(g,'w')=='checkmate'

# 4. an affordable respawn that blocks means it is only check, and the bot finds it
g.dead['w']=['B']; g.cp['w']=5
assert cc.status(g,'w')=='check'
assert cc.bot_respawn(g) and cc.has_safe_move(g,'w')
g=G([('h1','wK'),('g2','wP'),('h2','wP'),('a1','bR'),('a8','bK')])
g.dead['w']=['B']; g.cp['w']=2
assert cc.status(g,'w')=='checkmate', "a respawn you cannot afford saves nobody"

# 5. so does one that arrives and takes the attacker (nothing can block a Knight)
g=G([('h1','wK'),('g1','wR'),('g2','wP'),('h2','wP'),('f2','bN'),('a8','bK')])
assert cc.status(g,'w')=='checkmate'
g.dead['w']=['R']; g.cp['w']=5
print("smothered + Rook ->", cc.status(g,'w'), cc.saving_respawns(g,'w'))
assert cc.status(g,'w')=='check'

# 6. every move loses the King: mate, even when he is not in check yet
g=G([('h1','wK'),('f2','bQ'),('a8','bK')])
print("only bad moves   ->", cc.status(g,'w'))
assert not cc.king_open(g,'w') and cc.status(g,'w')=='checkmate'

# 7. no move at all, and not in check, forfeits the turn
g=G([('h1','wK'),('a8','bK')])
real=cc.legal_moves
cc.legal_moves=lambda game,color: []
try: assert cc.status(g,'w')=='blocked'
finally: cc.legal_moves=real

# 8. a piece still held by a mine gives no check
g=G([('h1','wK'),('g2','wP'),('h2','wP'),('a1','bR'),('a8','bK')])
g.stunned={S('a1'): g.plies+2}
assert cc.status(g,'w') is None

# 9. you MAY ignore check and leave your own King hanging
g=G([('e1','wK'),('e2','wR'),('e8','bR'),('a8','bK')])
assert (S('e2'),S('a2')) in cc.legal_moves(g,'w'), "legal"
assert (S('e2'),S('a2')) not in cc.safe_moves(g,'w'), "but the bot knows better"
print("\nCHECK / MATE TESTS PASSED")
