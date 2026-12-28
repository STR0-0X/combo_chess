"""A King is captured like any other piece - by an ordinary capture only."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import engine as cc
from bridge import Session, DEFAULT_CFG
S = lambda sq: (8 - int(sq[1]), "abcdefgh".index(sq[0]))
K = lambda sq: S(sq)[0] * 8 + S(sq)[1]

def G(pieces, turn='w', mines=(), dead=(), cp=0):
    s = Session(); s.new_game(-1); g = s.game
    g.board = [[None] * 8 for _ in range(8)]
    for sq, p in pieces.items():
        g.board[S(sq)[0]][S(sq)[1]] = p
    g.turn = turn
    g.mines = {S(m): 'b' for m in mines}
    g.rights = {k: False for k in g.rights}
    g.dead['w'] = list(dead); g.cp['w'] = cp
    return s, g

# every kind of piece, original and respawned, can take the King
for sq, kind in (('a8', 'R'), ('b3', 'B'), ('g3', 'Q'), ('f6', 'N'), ('f7', 'P')):
    for mark in ('', 'x'):
        s, g = G({'a1': 'wK', 'g8': 'bK', sq: 'w' + kind + mark, 'h2': 'wP'})
        assert K('g8') in s.moves_for(K(sq))['caps'], (kind, mark)
        assert s.do_move(K(sq), K('g8'))['winner'] == 'w', (kind, mark)
s, g = G({'f7': 'wK', 'g8': 'bK', 'h2': 'wP'})
assert s.do_move(K('f7'), K('g8'))['winner'] == 'w'
print("every piece can capture a King, respawned or not")

# but no beam, blast or combo ever does
s, g = G({'a1': 'wK', 'e1': 'wR', 'e6': 'bP', 'e7': 'bK', 'h2': 'wP'})
v = s.do_move(K('e1'), K('e6'))
assert v['winner'] is None and g.board[S('e7')[0]][S('e7')[1]] == 'bK'
s, g = G({'a1': 'wK', 'c1': 'wB', 'f4': 'bP', 'g5': 'bK', 'h2': 'wP'})
v = s.do_move(K('c1'), K('f4'))
assert v['winner'] is None and g.board[S('g5')[0]][S('g5')[1]] == 'bK'
s, g = G({'a1': 'wK', 'd3': 'wN', 'e5': 'bP', 'f7': 'bK', 'h2': 'wP'})
s.do_move(K('d3'), K('e5'))
assert K('f7') not in s.moves_for(K('e5'))['caps']
s, g = G({'a1': 'wK', 'd4': 'wP', 'e5': 'bP', 'f6': 'bP', 'e7': 'bK'})
g.cfg['pawn_mines'] = 0                       # the old pawn chain, inside the zone
s.do_move(K('d4'), K('e5'))
g.chain = {'sq': S('f6'), 'kills': 1, 'mode': 'pawn'}
g.board[S('f6')[0]][S('f6')[1]] = 'wP'
assert K('e7') not in s.moves_for(K('f6'))['caps']
g.cfg['pawn_mines'] = DEFAULT_CFG['pawn_mines']
print("no beam, blast or combo touches him")

# the turn it arrives, a respawned piece cannot take him - the next turn it can
s, g = G({'a1': 'wK', 'e8': 'bK', 'h7': 'bP', 'h2': 'wP'}, dead='R', cp=9)
s.do_respawn('R', K('e1'))
assert K('e8') not in s.moves_for(K('e1'))['caps']
s.do_move(K('h2'), K('h3')); s.do_move(K('h7'), K('h6'))   # Black ignores it
assert s.do_move(K('e1'), K('e8'))['winner'] == 'w'
print("respawned piece: not on arrival, yes a turn later")

# respawning onto a mine: pinned this turn, free on the next one
s, g = G({'a1': 'wK', 'a8': 'bK', 'h7': 'bP', 'h2': 'wP'}, mines=['e2', 'f2'],
         dead='R', cp=9)
v = s.do_respawn('R', K('e2'))
assert S('e2') not in g.mines and S('f2') in g.mines
assert K('e2') in v['stunned'] and not s.moves_for(K('e2'))['quiets']
s.do_move(K('h2'), K('h3')); v = s.do_move(K('h7'), K('h6'))
assert K('e2') not in v['stunned'] and s.moves_for(K('e2'))['quiets']
s, g = G({'a1': 'wK', 'a8': 'bK', 'h7': 'bP', 'h2': 'wP'}, dead='R', cp=9)
s.do_respawn('R', K('e2'))
assert s.moves_for(K('e2'))['quiets'], "no mine, no pin"
print("a mine under a respawn pins it for that turn")

# the bot does not vault its own King into the open
for _ in range(30):
    s, g = G({'e1': 'wK', 'a8': 'bK', 'e8': 'bR', 'd3': 'wN', 'e5': 'bP', 'h7': 'bP'})
    g.apply(S('d3'), S('e5'))
    assert cc.chain_choice(g) is None
# mate through the page's own bridge ends the game without a capture
s, g = G({'g1': 'wK', 'g8': 'bK', 'f7': 'bP', 'g7': 'bP', 'h7': 'bP', 'a1': 'wRx'})
v = s.do_move(K('a1'), K('a8'))
assert v['winner'] == 'w' and 'CHECKMATE' in v['log'][-1]
assert cc.king_pos(g.board, 'b') == S('g8')
print("\nKING CAPTURE TESTS PASSED")
