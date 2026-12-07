"""Castling, checked end to end: legality, execution, and every refusal."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc

CFG = dict(pawn_chain=3, pawn_mines=3, rook_penetration=1, rook_beam_range=0,
           bishop_min_range=2, bishop_blast_range=3, friendly_fire_cost=2,
           respawns_per_turn=1, revivals=1, respawn_surcharge=0,
           sudden_death_ply=160, snail_period=2, snail_accel=0, promote_to='Q',
           cost={'P': 2, 'N': 3, 'B': 3, 'R': 4, 'Q': 6})

S = lambda n: (8 - int(n[1]), "abcdefgh".index(n[0]))
AT = lambda g, n: g.board[S(n)[0]][S(n)[1]]
ALL = {'wK': True, 'wQ': True, 'bK': True, 'bQ': True}


def fresh(pieces, rights=None, mines=()):
    g = cc.Game(dict(CFG))
    g.board = [[None] * 8 for _ in range(8)]
    for sq, p in pieces.items():
        g.board[S(sq)[0]][S(sq)[1]] = p
    g.rights = dict(rights if rights is not None else ALL)
    g.mines = {S(m): 'w' for m in mines}
    return g


def can(g, frm, to):
    q, _ = cc.gen_moves(g.board, g.mines, *S(frm), g.cfg, rights=g.rights)
    return S(to) in q


BASE_W = {'e1': 'wK', 'a1': 'wR', 'h1': 'wR', 'e8': 'bK'}
BASE_B = {'e8': 'bK', 'a8': 'bR', 'h8': 'bR', 'e1': 'wK'}

# -- all four castles are offered ------------------------------------------
g = fresh(BASE_W)
assert can(g, 'e1', 'g1'), "white king-side not offered"
assert can(g, 'e1', 'c1'), "white queen-side not offered"
g = fresh(BASE_B)
assert can(g, 'e8', 'g8'), "black king-side not offered"
assert can(g, 'e8', 'c8'), "black queen-side not offered"
print("all four castles are offered ............................... ok")

# -- and they actually execute: king AND rook both move --------------------
for side, kto, rfrom, rto in (('king', 'g1', 'h1', 'f1'),
                              ('queen', 'c1', 'a1', 'd1')):
    g = fresh(BASE_W)
    g.turn = 'w'
    g.apply(S('e1'), S(kto))
    assert AT(g, kto) == 'wK', f"{side}-side: king not on {kto}"
    assert AT(g, rto) == 'wR', f"{side}-side: rook not on {rto}"
    assert AT(g, 'e1') is None and AT(g, rfrom) is None, \
        f"{side}-side: a piece was left behind"
    assert not g.rights['wK'] and not g.rights['wQ'], \
        f"{side}-side: castling rights survived"
print("king and rook both land correctly, rights spent ............ ok")

# black, both wings
for kto, rfrom, rto in (('g8', 'h8', 'f8'), ('c8', 'a8', 'd8')):
    g = fresh(BASE_B)
    g.turn = 'b'
    g.apply(S('e8'), S(kto))
    assert AT(g, kto) == 'bK' and AT(g, rto) == 'bR' and AT(g, rfrom) is None
print("black castles correctly on both wings ...................... ok")

# -- a piece in the way blocks it -------------------------------------------
g = fresh(dict(BASE_W, f1='wB'))
assert not can(g, 'e1', 'g1'), "castled through its own bishop"
assert can(g, 'e1', 'c1'), "queen-side should still be fine"
g = fresh(dict(BASE_W, b1='wN'))
assert not can(g, 'e1', 'c1'), "castled through the b1 knight"
print("a piece in the way blocks that side only ................... ok")

# -- out of, through, and into check ----------------------------------------
g = fresh(dict(BASE_W, e5='bR'))          # checking down the e-file
assert not can(g, 'e1', 'g1') and not can(g, 'e1', 'c1'), "castled out of check"
print("cannot castle out of check ................................. ok")

g = fresh(dict(BASE_W, f5='bR'))          # f1 attacked
assert not can(g, 'e1', 'g1'), "castled through an attacked square"
print("cannot castle through an attacked square ................... ok")

g = fresh(dict(BASE_W, g5='bR'))          # g1 attacked - the landing square
assert not can(g, 'e1', 'g1'), "castled into check"
print("cannot castle into check ................................... ok")

# b1 attacked is fine queen-side: the king never stands there
g = fresh(dict(BASE_W, b5='bR'))
assert can(g, 'e1', 'c1'), "b1 being attacked must not stop queen-side"
print("queen-side allowed when only b1 is attacked ................ ok")

# -- rights, once spent, stay spent -----------------------------------------
g = fresh(BASE_W, rights={'wK': False, 'wQ': True, 'bK': True, 'bQ': True})
assert not can(g, 'e1', 'g1') and can(g, 'e1', 'c1')
print("a spent right disables only its own side ................... ok")

# -- a respawned rook can never castle --------------------------------------
g = fresh(dict(BASE_W, h1='wRx'))         # 'x' marks a used life
assert not can(g, 'e1', 'g1'), "castled with a revived rook"
assert can(g, 'e1', 'c1'), "the untouched rook should still work"
print("a respawned rook cannot castle ............................. ok")

# -- a mine on the path blocks it (mines stop movement) ---------------------
g = fresh(BASE_W, mines=['f1'])
assert not can(g, 'e1', 'g1'), "castled across a mine"
g = fresh(BASE_W, mines=['b1'])
assert not can(g, 'e1', 'c1'), "castled across a mine on b1"
print("a mine on the path blocks castling ......................... ok")

# -- a snail standing in the way is a body like any other -------------------
g = fresh(dict(BASE_W, f1='sw'))
g.snails_out = True
assert not can(g, 'e1', 'g1'), "castled straight through a snail"
print("a snail in the way blocks castling ......................... ok")

print("\nCASTLING OK")
