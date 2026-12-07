import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
CFG = dict(pawn_chain=3,rook_penetration=1,rook_beam_range=0,
           bishop_min_range=2,bishop_blast_range=3,friendly_fire_cost=2,
           respawns_per_turn=1,promote_to='Q',respawn_surcharge=0,revivals=1,
           snail_period=2,cost={'P':2,'N':3,'B':3,'R':4,'Q':6})
S=lambda sq:(8-int(sq[1]),"abcdefgh".index(sq[0]))
blank=lambda:[[None]*8 for _ in range(8)]
def put(b,sq,p): b[S(sq)[0]][S(sq)[1]]=p
nm=lambda L: sorted(cc.sq_name(*x) for x in L)

# 1. both snails start exactly 4 steps from the king they hunt
g=cc.Game(CFG); g.spawn_at=0
g.spawn_snails()
for tag,(r,c) in cc.SNAIL_START.items(): g.board[r][c]=tag
cheb=lambda a,b: max(abs(a[0]-b[0]),abs(a[1]-b[1]))
for tag,pos in g.snail_positions().items():
    k=cc.king_pos(g.board, tag[1])
    print(f"  {tag} at {cc.sq_name(*pos)} hunting the {tag[1]} king: "
          f"{cheb(pos,k)} steps")
    assert cheb(pos,k)==4

# 2. nothing can capture a snail
g=cc.Game(CFG); g.board=blank()
put(g.board,'e1','wK'); put(g.board,'e8','bK')
put(g.board,'d4','sw'); put(g.board,'a4','wR'); put(g.board,'c3','wB')
put(g.board,'c6','wN'); put(g.board,'c3','wQ')
for sq in ('a4','c3'):
    q,caps = cc.gen_moves(g.board, g.mines,*S(sq),CFG)
    assert S('d4') not in caps, f"{sq} must not be able to take the snail"
print("  rook and queen cannot capture a snail:", nm(caps)[:4], "...")

# 3. a rook beam breaks against the shell
g=cc.Game(CFG); g.board=blank()
put(g.board,'e1','wK'); put(g.board,'h8','bK')
put(g.board,'a1','wR'); put(g.board,'a3','bP'); put(g.board,'a4','sw')
put(g.board,'a5','bN')
coll = cc.rook_collateral(g.board,S('a1'),S('a3'),'w',3)
print("  beam past a snail:", nm(coll) or "stopped at the shell")
assert coll==[]

# 4. the snail crawls one step toward its king and eats what is there
g=cc.Game(CFG); g.board=blank(); g.snails_out=True
put(g.board,'e1','wK'); put(g.board,'e8','bK')
put(g.board,'c3','sw'); put(g.board,'d2','wP')
eaten = g.advance_snails()
print("  crawl:", [f"{cc.NAME[v[1]]}@{cc.sq_name(r,c)}" for r,c,v in eaten],
      "| snail now at", cc.sq_name(*g.snail_positions()['sw']))
assert g.board[6][3]=='sw' and g.dead['w']==['P']
assert g.score['w']['kills']==0 and g.score['b']['kills']==0, "no CP for a snail kill"

# 5. reaching the king ends the game
g=cc.Game(CFG); g.board=blank(); g.snails_out=True
put(g.board,'e1','wK'); put(g.board,'a8','bK'); put(g.board,'d2','sw')
g.advance_snails()
print("  snail reaches the white king ->", g.winner, "|", g.log[-1])
assert g.winner=='b'

# 6. a blocker buys exactly one crawl
g=cc.Game(CFG); g.board=blank(); g.snails_out=True
put(g.board,'e1','wK'); put(g.board,'a8','bK')
put(g.board,'c3','sw'); put(g.board,'d2','wR')
g.advance_snails(); assert g.winner is None and g.board[6][3]=='sw'
g.advance_snails()
print("  a rook delays it one crawl, then ->", g.winner)
assert g.winner=='b'

# 7. the clock
g=cc.Game(CFG); g.snails_out=True
print("  due in:", [ (g.end_turn(), g.snails_due_in())[1] for _ in range(4) ])
print("\nSNAIL TESTS PASSED")

# -- both snails arriving on the same crawl is a draw, not a coin flip ------
g = cc.Game(dict(CFG))
g.board = [[None] * 8 for _ in range(8)]
g.board[4][1] = 'wK'      # b4
g.board[4][3] = 'bK'      # d4
g.board[4][0] = 'sw'      # a4, hunts white, one step away
g.board[4][4] = 'sb'      # e4, hunts black, one step away
g.snails_out = True
eaten = g.advance_snails()
assert g.winner is None, f"a simultaneous double kill picked a winner: {g.winner}"
assert g.draw_reason, "both kings eaten should be a draw"
wins = [l for l in g.log if 'wins' in l]
assert not wins, f"contradictory win lines logged: {wins}"
print("both kings eaten on one crawl -> draw ................ ok")

# a single king still loses normally
g2 = cc.Game(dict(CFG))
g2.board = [[None] * 8 for _ in range(8)]
g2.board[4][1] = 'wK'
g2.board[0][7] = 'bK'
g2.board[4][0] = 'sw'
g2.snails_out = True
g2.advance_snails()
assert g2.winner == 'b', f"one king eaten should lose, got {g2.winner}"
assert not g2.draw_reason
print("one king eaten -> that side loses .................... ok")
