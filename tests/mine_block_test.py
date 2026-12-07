"""A mine stops a slider dead. You land on it; you never pass over it."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc

CFG = dict(pawn_chain=3, pawn_mines=3, rook_penetration=1, rook_beam_range=0,
           bishop_min_range=2, bishop_blast_range=3, friendly_fire_cost=2,
           respawns_per_turn=1, revivals=1, respawn_surcharge=0,
           sudden_death_ply=160, snail_period=2, snail_accel=0, promote_to='Q',
           cost={'P': 2, 'N': 3, 'B': 3, 'R': 4, 'Q': 6})

S = lambda n: (8 - int(n[1]), "abcdefgh".index(n[0]))
N = lambda rc: "abcdefgh"[rc[1]] + str(8 - rc[0])


def fresh(pieces, mines=()):
    g = cc.Game(dict(CFG))
    g.board = [[None] * 8 for _ in range(8)]
    for sq, p in pieces.items():
        r, c = S(sq)
        g.board[r][c] = p
    g.mines = {S(m): 'w' for m in mines}
    return g


# -- a rook stops on the mine and cannot reach past it ----------------------
g = fresh({'a1': 'wR', 'e1': 'wK', 'h8': 'bK', 'a7': 'bP'}, mines=['a4'])
q, caps = cc.gen_moves(g.board, g.mines, *S('a1'), g.cfg)
reach = {N(x) for x in q} | {N(x) for x in caps}
assert 'a4' in reach, "the rook must be able to stop ON the mine"
for beyond in ('a5', 'a6', 'a7'):
    assert beyond not in reach, f"the rook walked over the mine to {beyond}"
print("rook stops on a4, cannot reach a5/a6/a7 ..................... ok")

# with no mine it sweeps the whole file and takes the pawn
g2 = fresh({'a1': 'wR', 'e1': 'wK', 'h8': 'bK', 'a7': 'bP'})
q2, caps2 = cc.gen_moves(g2.board, g2.mines, *S('a1'), g2.cfg)
assert 'a7' in {N(x) for x in caps2}, "without a mine the capture is there"
print("same rook with no mine reaches a7 .......................... ok")

# -- the queen is stopped the same way, on a diagonal -----------------------
g3 = fresh({'c1': 'wQ', 'e1': 'wK', 'h8': 'bK', 'f4': 'bP'}, mines=['e3'])
q3, caps3 = cc.gen_moves(g3.board, g3.mines, *S('c1'), g3.cfg)
reach3 = {N(x) for x in q3} | {N(x) for x in caps3}
assert 'e3' in reach3 and 'f4' not in reach3, "queen crossed a diagonal mine"
print("queen stops on e3, cannot reach f4 ......................... ok")

# -- your own mine stops you too: mines belong to nobody --------------------
g4 = fresh({'a1': 'wR', 'e1': 'wK', 'h8': 'bK'}, mines=['a4'])
g4.mines[S('a4')] = 'w'
q4, _ = cc.gen_moves(g4.board, g4.mines, *S('a1'), g4.cfg)
assert S('a5') not in q4, "a side walked over the mine it laid itself"
print("a mine stops the side that laid it ......................... ok")

# -- a knight jumps clean over ----------------------------------------------
g5 = fresh({'b1': 'wN', 'e1': 'wK', 'h8': 'bK'}, mines=['b2', 'c2'])
q5, _ = cc.gen_moves(g5.board, g5.mines, *S('b1'), g5.cfg)
assert S('c3') in q5, "the knight should jump over mines, not be stopped"
print("knight jumps over mines .................................... ok")

# -- a pawn's double step is blocked by a mine in front ---------------------
g6 = fresh({'e2': 'wP', 'e1': 'wK', 'h8': 'bK'}, mines=['e3'])
q6, _ = cc.gen_moves(g6.board, g6.mines, *S('e2'), g6.cfg)
assert S('e3') in q6, "the pawn may still step onto the mine"
assert S('e4') not in q6, "the pawn double-stepped over a mine"
print("pawn halts on the mine, no double step ..................... ok")

# -- and therefore a mine blocks check --------------------------------------
g7 = fresh({'a1': 'wR', 'h1': 'wK', 'a8': 'bK'}, mines=['a4'])
assert not cc.in_check(g7.board, g7.mines, g7.cfg, 'b'), \
    "a rook cannot check through a mine it could not move through"
g8 = fresh({'a1': 'wR', 'h1': 'wK', 'a8': 'bK'})
assert cc.in_check(g8.board, g8.mines, g8.cfg, 'b'), \
    "with the mine gone the check is back"
print("a mine blocks check, consistent with movement .............. ok")

# -- castling cannot cross a mine -------------------------------------------
g9 = fresh({'e1': 'wK', 'h1': 'wR', 'a8': 'bK'}, mines=['f1'])
g9.rights = {'wK': True, 'wQ': False, 'bK': False, 'bQ': False}
q9, _ = cc.gen_moves(g9.board, g9.mines, *S('e1'), g9.cfg, rights=g9.rights)
assert S('g1') not in q9, "the king castled over a mine"
g10 = fresh({'e1': 'wK', 'h1': 'wR', 'a8': 'bK'})
g10.rights = {'wK': True, 'wQ': False, 'bK': False, 'bQ': False}
q10, _ = cc.gen_moves(g10.board, g10.mines, *S('e1'), g10.cfg, rights=g10.rights)
assert S('g1') in q10, "castling is legal once the mine is gone"
print("castling cannot cross a mine ............................... ok")

# -- landing on the mine still pins, and clears the mine --------------------
g11 = fresh({'a1': 'wR', 'e1': 'wK', 'h8': 'bK'}, mines=['a4'])
g11.turn = 'w'
g11.apply(S('a1'), S('a4'))
assert S('a4') not in g11.mines, "the mine should be spent once triggered"
assert g11.is_stunned(S('a4')), "the rook that stopped on it must be pinned"
print("stopping on a mine sets it off and pins the piece .......... ok")

print("\nMINE BLOCKING OK")
