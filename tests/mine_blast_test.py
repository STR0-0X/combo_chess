"""Explosions set mines off. Beams do not.

A Bishop's blast clears any mine inside it; a Rook's beam flies over a mine
and leaves it where it is.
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
NM = lambda rc: "abcdefgh"[rc[1]] + str(8 - rc[0])


def fresh(pieces, mines=()):
    g = cc.Game(dict(CFG))
    g.board = [[None] * 8 for _ in range(8)]
    for sq, p in pieces.items():
        g.board[S(sq)[0]][S(sq)[1]] = p
    g.mines = {S(m): 'b' for m in mines}
    return g


# A bishop on c1 taking on f4 blasts e5, g3 and g5 (the established geometry).
# Put a mine on g5 and it should go up with the blast.
g = fresh({'c1': 'wB', 'e1': 'wK', 'a8': 'bK', 'f4': 'bP'}, mines=['g5'])
hits = cc.blast_mine_hits(g.board, g.mines, S('c1'), S('f4'), g.cfg)
assert [NM(h) for h in hits] == ['g5'], f"expected g5 in the blast, got {hits}"
g.turn = 'w'
g.apply(S('c1'), S('f4'))
assert S('g5') not in g.mines, "the blast should have set the mine off"
assert "detonated" in g.log[0], f"the detonation should be logged: {g.log[0]}"
print("a bishop blast sets off a mine inside it .................. ok")

# a mine outside the blast is untouched
g2 = fresh({'c1': 'wB', 'e1': 'wK', 'a8': 'bK', 'f4': 'bP'}, mines=['a5'])
g2.turn = 'w'
g2.apply(S('c1'), S('f4'))
assert S('a5') in g2.mines, "a mine nowhere near the blast must survive"
print("a mine outside the blast survives ......................... ok")

# -- a beam does NOT set mines off -----------------------------------------
# rook a1 takes a3; the beam carries to a4. A mine on a4 must survive.
g3 = fresh({'a1': 'wR', 'e1': 'wK', 'h8': 'bK', 'a3': 'bP', 'a4': None},
           mines=['a4'])
g3.board[S('a4')[0]][S('a4')[1]] = None
hits3 = cc.blast_mine_hits(g3.board, g3.mines, S('a1'), S('a3'), g3.cfg)
assert hits3 == [], "a rook is not an explosion"
g3.turn = 'w'
g3.apply(S('a1'), S('a3'))
assert S('a4') in g3.mines, "the beam must fly over the mine, not clear it"
print("a rook beam flies over a mine, leaving it ................. ok")

# a queen has no blast either
g4 = fresh({'c1': 'wQ', 'e1': 'wK', 'a8': 'bK', 'd2': 'bP'}, mines=['e3'])
assert cc.blast_mine_hits(g4.board, g4.mines, S('c1'), S('d2'), g4.cfg) == [], \
    "the queen does not explode"
print("the queen sets off nothing ................................ ok")

# -- a bishop too close to explode clears nothing --------------------------
# bishop_blast_range is 3, so a capture two squares away does not detonate
g5 = fresh({'c1': 'wB', 'e1': 'wK', 'a8': 'bK', 'e3': 'bP'}, mines=['f4'])
assert cc.blast_mine_hits(g5.board, g5.mines, S('c1'), S('e3'), g5.cfg) == [], \
    "a close capture does not explode, so no mine goes off"
print("a bishop too close to explode clears nothing .............. ok")

# -- a dome and a mine can never coexist, so there is no interaction --------
# the real rule: a king clears every mine in his dome, at the end of any turn
g6 = fresh({'e1': 'wK', 'h8': 'bK', 'a1': 'wR'}, mines=['g5'])
assert g6.in_any_dome(S('g5')) is False, "g5 starts in the open"
g6.board[S('h8')[0]][S('h8')[1]] = None
g6.board[S('h5')[0]][S('h5')[1]] = 'bK'      # the dome now covers g5
assert g6.in_any_dome(S('g5')), "the king's dome should now cover g5"
g6.sweep_mines()
assert S('g5') not in g6.mines, \
    "a king walking up to a mine must clear it - the dome nullifies all mines"
print("a king's dome clears every mine inside it ................. ok")

# so a blast can never meet a mine inside a dome: after any turn, there are none
g7 = fresh({'c1': 'wB', 'e1': 'wK', 'h5': 'bK', 'f4': 'bP'}, mines=['g5'])
g7.turn = 'w'
g7.end_turn()
assert S('g5') not in g7.mines, \
    "the sweep runs every turn, so no mine survives inside a dome to be blasted"
print("no mine ever survives in a dome to be blasted ............. ok")

# -- detonating a mine clears any pin sitting on that square ---------------
g7 = fresh({'c1': 'wB', 'e1': 'wK', 'a8': 'bK', 'f4': 'bP'}, mines=['g5'])
g7.stunned[S('g5')] = 999
g7.turn = 'w'
g7.apply(S('c1'), S('f4'))
assert not g7.is_stunned(S('g5')), "the square should be clean after detonation"
print("detonation leaves the square clean ....................... ok")

print("\nMINE BLAST OK")
