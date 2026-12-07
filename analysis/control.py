"""Control: the SAME agent on a board with every Combo Chess ability disabled.
That is standard chess (bar castling / en passant), so any King kill-share it
produces is a property of the agent, not of the game design."""
import copy, io, contextlib, sys
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import simulate as S

VANILLA = dict(S.DEFAULT_CFG)
VANILLA.update({
    'pawn_chain': 1,          # no overrun
    'rook_penetration': 0,    # no beam
    'rook_beam_range': 0,
    'bishop_min_range': 1,    # ordinary bishop, no blast reach limit
    'respawns_per_turn': 0,   # nothing comes back
    'revivals': 0,
})
VANILLA['cost'] = dict(S.DEFAULT_CFG['cost'])

if __name__ == "__main__":
    print("config:", {k: v for k, v in VANILLA.items() if k != 'cost'})
