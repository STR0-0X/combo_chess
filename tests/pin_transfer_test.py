"""The pin belongs to the piece, not the ground.

Kill the piece that set a mine off and the pin dies with it; whatever takes
its place on that square arrives free.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc

CFG = dict(pawn_chain=3, pawn_mines=3, rook_penetration=1, rook_beam_range=0,
           bishop_min_range=2, bishop_blast_range=3, friendly_fire_cost=2,
           respawns_per_turn=1, revivals=1, respawn_surcharge=0,
           sudden_death_ply=160, snail_period=2, snail_accel=0, promote_to='Q',
           cost={'P': 2, 'N': 3, 'B': 3, 'R': 4, 'Q': 6})

S = lambda n: (8 - int(n[1]), "abcdefgh".index(n[0]))


def fresh(pieces, mines=()):
    g = cc.Game(dict(CFG))
    g.board = [[None] * 8 for _ in range(8)]
    for sq, p in pieces.items():
        g.board[S(sq)[0]][S(sq)[1]] = p
    g.mines = {S(m): 'w' for m in mines}
    return g


# -- the bug: a knight taking a pinned pawn inherited the pin ---------------
g = fresh({'e1': 'wK', 'a8': 'bK', 'd5': 'bP', 'c3': 'wN'}, mines=['d4'])
g.turn = 'b'
g.apply(S('d5'), S('d4'))                      # the pawn steps on the mine
assert g.is_stunned(S('d4')), "the pawn that set it off must be pinned"
assert S('d4') not in g.mines, "the mine is spent"
g.turn = 'w'
g.apply(S('c3'), S('d5'))                      # reposition the knight
g.turn = 'w'
g.apply(S('d5'), S('d4'))                      # knight takes the pinned pawn
assert g.board[S('d4')[0]][S('d4')[1]] == 'wN', "the knight should be on d4"
assert not g.is_stunned(S('d4')), \
    "killing the pinned piece must clear the pin - the knight arrives free"
print("knight taking a pinned pawn is NOT pinned ................. ok")

# -- the same when collateral does the killing ------------------------------
g2 = fresh({'e1': 'wK', 'a8': 'bK', 'a4': 'bP'}, mines=['a5'])
g2.turn = 'b'
g2.apply(S('a4'), S('a5'))
assert g2.is_stunned(S('a5'))
g2.stunned_check = True
# remove it the way a beam would
g2.kill(S('a5')[0], S('a5')[1], 'R', 'w')
assert not g2.is_stunned(S('a5')), "collateral must clear the pin too"
print("a pinned piece killed by collateral clears the pin ........ ok")

# -- and when a snail eats it -----------------------------------------------
# the snail walks straight at its king, so put them on one rank
g3 = fresh({'h5': 'wK', 'a8': 'bK', 'c4': 'wP'}, mines=['c5'])
g3.turn = 'w'
g3.apply(S('c4'), S('c5'))
assert g3.is_stunned(S('c5')), "the pawn is pinned on c5"
g3.board[S('b5')[0]][S('b5')[1]] = 'sw'
g3.snails_out = True
g3.advance_snails()                            # the snail crawls onto c5
assert not g3.is_stunned(S('c5')), "a snail eating the pinned piece clears it"
print("a snail eating a pinned piece clears the pin .............. ok")

# -- the pin itself still works ---------------------------------------------
g4 = fresh({'e1': 'wK', 'a8': 'bK', 'd5': 'bP'}, mines=['d4'])
g4.turn = 'b'
g4.apply(S('d5'), S('d4'))
q, caps = cc.gen_moves(g4.board, g4.mines, *S('d4'), g4.cfg,
                       stunned=g4.is_stunned(S('d4')))
assert not q and not caps, "a pinned piece must have no moves at all"
print("a piece that sets off a mine is still pinned .............. ok")

print("\nPIN TRANSFER OK")
