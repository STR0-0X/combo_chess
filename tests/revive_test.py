import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
CFG = dict(pawn_chain=3,rook_penetration=1,rook_beam_range=0,bishop_min_range=3,
           friendly_fire_cost=2,respawns_per_turn=1,promote_to='Q',
           respawn_surcharge=0,revivals=1,cost={'P':2,'N':3,'B':3,'R':4,'Q':6})
S=lambda sq:(8-int(sq[1]),"abcdefgh".index(sq[0]))
blank=lambda:[[None]*8 for _ in range(8)]
def put(b,sq,p): b[S(sq)[0]][S(sq)[1]]=p

g=cc.Game(CFG); g.board=blank()
put(g.board,'e1','wK'); put(g.board,'e8','bK')
put(g.board,'d4','wP'); put(g.board,'e5','bR')
g.turn='b'
# black takes the white pawn -> it enters the graveyard
g.apply(S('e5'),S('d4'))
print("1st death  -> white graveyard:", g.dead['w'])
assert g.dead['w']==['P']

# white revives it
g.turn='w'; g.cp['w']=5
g.respawn('P', *S('b2'))
piece = g.board[6][1]
print("respawned  -> piece string:", piece, "| lives used:", cc.lives_used(piece))
assert piece=='wPx'

# it dies again -> gone for good
put(g.board,'b5','bR'); g.turn='b'
g.apply(S('b5'),S('b2'))
print("2nd death  -> white graveyard:", g.dead['w'], "(should be empty)")
assert g.dead['w']==[]

# a revived pawn that promotes keeps its tag
g2=cc.Game(CFG); g2.board=blank()
put(g2.board,'e1','wK'); put(g2.board,'a8','bK')
put(g2.board,'d7','wPx'); put(g2.board,'e8','bR'); g2.turn='w'
g2.apply(S('d7'),S('e8'))
print("promoted revived pawn ->", g2.board[0][4])
assert g2.board[0][4]=='wQx'
g3=cc.Game(CFG); g3.board=g2.board
put(g3.board,'e5','bR'); g3.turn='b'
g3.apply(S('e5'),S('e8'))
print("that queen dies       -> graveyard:", g3.dead['w'], "(stays empty)")
assert g3.dead['w']==[]

# total material is now bounded: at most 2x the starting set can ever exist
print("\nONE-LIFE TESTS PASSED")
