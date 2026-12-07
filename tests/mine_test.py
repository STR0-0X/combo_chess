"""Pawn mines: laid on a capture, non-lethal, dome-proof, swept by kings."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
CFG = dict(pawn_chain=3,pawn_mines=3,rook_penetration=1,rook_beam_range=0,
           bishop_min_range=2,bishop_blast_range=3,friendly_fire_cost=2,
           respawns_per_turn=1,promote_to='Q',respawn_surcharge=0,revivals=1,
           snail_period=2,snail_accel=0,sudden_death_ply=160,
           cost={'P':2,'N':3,'B':3,'R':4,'Q':6})
S=lambda sq:(8-int(sq[1]),"abcdefgh".index(sq[0]))
blank=lambda:[[None]*8 for _ in range(8)]
def put(b,sq,p): b[S(sq)[0]][S(sq)[1]]=p
def G(pieces,turn='w'):
    g=cc.Game(CFG); g.board=blank()
    for sq,p in pieces: put(g.board,sq,p)
    g.turn=turn; return g
names=lambda d: {cc.sq_name(*k):v for k,v in d.items()}

# 1. a capture leaves a mine behind; a quiet move does not
g=G([('e1','wK'),('a8','bK'),('d4','wP'),('e5','bP')])
g.apply(S('d4'),S('e5'))
print("  capture      ->", names(g.mines), "| supply", g.mine_supply['w'])
assert names(g.mines)=={'d4':'w'} and g.mine_supply['w']==2

g=G([('e1','wK'),('a8','bK'),('d4','wP')])
g.apply(S('d4'),S('d5'))
assert not g.mines; print("  quiet move   -> no mine")

# 2. mines are never laid inside a dome
g=G([('e1','wK'),('e8','bK'),('d2','wP'),('e3','bP')])
g.apply(S('d2'),S('e3'))
print("  capture from inside own dome ->", names(g.mines) or "none laid")
assert not g.mines, "d2 is inside White's dome"

# 3. a king walking near a mine detonates it harmlessly
g=G([('b1','wK'),('e8','bK'),('h2','wP')])
g.mines[S('c2')]='b'            # c2 is inside b1's 3x3
g.apply(S('h2'),S('h3'))        # end_turn runs the sweep
print("  mine at c2 beside the white king on b1 ->",
      "cleared" if S('c2') not in g.mines else "STILL THERE")
assert S('c2') not in g.mines
assert not g.stunned, "a swept mine must pin nobody"

# a mine two squares from a king survives
g=G([('a1','wK'),('e8','bK'),('h2','wP')])
g.mines[S('c3')]='b'            # c3 is two squares from a1
g.apply(S('h2'),S('h3'))
assert S('c3') in g.mines; print("  mine 2 squares away          -> survives")

# 4. stepping on a mine pins the piece for its next turn, non-lethally
g=G([('e1','wK'),('a8','bK'),('h8','bR')],turn='b')
g.mines[S('h4')]='w'
g.apply(S('h8'),S('h4'))
print("  black rook onto a mine ->", g.log[-1].split('[')[-1].rstrip(']'))
assert g.board[4][7]=='bR', "the piece survives - mines are not lethal"
assert g.is_stunned(S('h4')), "and it is pinned"
assert S('h4') not in g.mines, "the mine is consumed"
lm=[m for m in cc.legal_moves(g,'b') if m[0]==S('h4')]
assert not lm, "a pinned piece has no legal moves on its turn"
print("  pinned piece legal moves:", len(lm))

# 5. snails crawl straight over a mine
g=G([('e4','wK'),('a8','bK')]); g.snails_out=True
put(g.board,'c4','sw'); g.mines[S('d4')]='b'
g.advance_snails()
print("  snail crawls over a mine ->",
      "unaffected" if not g.stunned else "PINNED (wrong)")
assert not g.stunned

# 6. turning mines off restores the capture chain
import copy
c2=copy.deepcopy(CFG); c2['pawn_mines']=0
g=cc.Game(c2); g.board=blank()
for sq,p in [('e1','wK'),('a8','bK'),('d4','wP'),('e5','bP'),('f6','bP')]:
    put(g.board,sq,p)
g.turn='w'; g.apply(S('d4'),S('e5'))
assert g.chain is not None, "chain should be back when mines are off"
print("  pawn_mines=0 -> capture chain restored")
print("\nMINE TESTS PASSED")

# 7. a king is never pinned - he clears mines by reaching them
g=G([('a1','wK'),('h8','bK'),('h1','wR')])
g.mines[S('a2')]='b'
g.apply(S('a1'),S('a2'))
assert not g.is_stunned(S('a2')) and S('a2') not in g.mines
print("  king walks onto a mine   -> cleared, not pinned")

# 8. being mined shut is a lost turn, not a stalemate
g=G([('a1','wK'),('h8','bK')])
g.stunned[S('a1')] = g.plies + 3
assert cc.status(g,'w')=='pinned'
print("  every move mined shut    -> 'pinned', the turn just passes")

# a real stalemate is still a stalemate
g=G([('h1','wK'),('f2','bQ'),('a8','bK')])
assert cc.status(g,'w')=='stalemate'
print("  genuine stalemate        -> still a stalemate")
print("\nMINE EDGE CASES PASSED")
