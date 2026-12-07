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

# 3. back-rank mate
g=G([('h1','wK'),('g2','wP'),('h2','wP'),('a1','bR'),('a8','bK')])
print("back rank        ->", cc.status(g,'w'))
assert cc.status(g,'w')=='checkmate'

# 4. same position, but White can respawn a Bishop to block -> only check
g=G([('h1','wK'),('g2','wP'),('h2','wP'),('a1','bR'),('a8','bK')])
g.dead['w']=['B']; g.cp['w']=5
print("  + a spare Bishop ->", cc.status(g,'w'),
      "| blocks:", [ (k,cc.sq_name(*sq)) for k,sq in cc.blocking_respawns(g,'w')])
assert cc.status(g,'w')=='check'

# 5. stalemate
g=G([('h1','wK'),('f2','bQ'),('a8','bK')])
print("stalemate        ->", cc.status(g,'w'))
assert cc.status(g,'w')=='stalemate'

# 6. you may not leave your own King hanging
g=G([('e1','wK'),('e2','wR'),('e8','bR'),('a8','bK')])
lm = cc.legal_moves(g,'w')
moved_rook_off_file = [m for m in lm if m[0]==S('e2') and m[1][1]!=4]
print("pinned rook, off-file moves:", len(moved_rook_off_file))
assert not moved_rook_off_file, "the rook is pinned"

# 7. a chain may be the only escape
g=G([('e1','wK'),('d4','wP'),('e5','bR'),('f5','bP'),('a8','bK')])
# bP e5 is not checking; set up: black rook on e5 checks along the file
print("chain escape available:", bool(cc.legal_moves(g,'w')))
print("\nCHECK / MATE TESTS PASSED")
