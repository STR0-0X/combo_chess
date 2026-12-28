"""Combo Chess - the rules.

This is the single source of truth for the game. The browser runs this exact
file through MicroPython (WebAssembly); the test suite runs it on CPython.
There is no second implementation to drift out of step.

Pure standard library, and deliberately nothing that MicroPython lacks: no
copy, no itertools, no dataclasses.
"""

import random

FILES = "abcdefgh"

GLYPH = {
    'wK': '\u2654', 'wQ': '\u2655', 'wR': '\u2656',
    'wB': '\u2657', 'wN': '\u2658', 'wP': '\u2659',
    'bK': '\u265A', 'bQ': '\u265B', 'bR': '\u265C',
    'bB': '\u265D', 'bN': '\u265E', 'bP': '\u265F',
}

NAME = {'K': 'King', 'Q': 'Queen', 'R': 'Rook',
        'B': 'Bishop', 'N': 'Knight', 'P': 'Pawn',
        'W': 'Snail', 'B#': 'Snail'}

# scoreboard values, re-tuned for this game: the Bishop hits harder than a
# chess bishop and the Queen has no combo, so they are not chess numbers.
VALUE = {'P': 1, 'N': 3, 'B': 4, 'R': 4, 'Q': 4, 'K': 0}

# a5 hunts White, h4 hunts Black - both exactly 4 steps from their target
SNAIL_START = {'sw': (3, 0), 'sb': (4, 7)}


def in_board(r, c):
    return 0 <= r < 8 and 0 <= c < 8


def sq_name(r, c):
    return f"{FILES[c]}{8 - r}"


def is_snail(p):
    """Snails are a third faction: 's' plus the colour of the king they hunt.
    They cannot be captured, blocked, or destroyed by anything."""
    return p is not None and p[0] == 's'


def lives_used(p):
    """How many times this piece has already been brought back."""
    return len(p) - 2


def opp(color):
    return 'b' if color == 'w' else 'w'


def sign(x):
    return (x > 0) - (x < 0)


def start_board():
    b = [[None] * 8 for _ in range(8)]
    back = "RNBQKBNR"
    for c in range(8):
        b[0][c] = 'b' + back[c]
        b[1][c] = 'bP'
        b[6][c] = 'wP'
        b[7][c] = 'w' + back[c]
    return b


def king_pos(board, color):
    for r in range(8):
        for c in range(8):
            if board[r][c] == color + 'K':
                return (r, c)
    return None


def zone_blocks(board, origin, sq):
    """A Fortress Zone blocks anything ENTERING it from outside - whoever fired,
    whatever the collateral. A beam that starts inside a zone leaves freely."""
    for col in 'wb':
        z = fortress(board, col)
        if sq in z and origin not in z:
            return True
    return False


def fortress(board, color):
    """The 3x3 immunity aura around `color`'s king."""
    kp = king_pos(board, color)
    if kp is None:
        return set()
    out = set()
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            r, c = kp[0] + dr, kp[1] + dc
            if in_board(r, c):
                out.add((r, c))
    return out


# ----------------------------------------------------------------------------
# move generation
# ----------------------------------------------------------------------------

KNIGHT_OFFSETS = [(-2, -1), (-2, 1), (-1, -2), (-1, 2),
                  (1, -2), (1, 2), (2, -1), (2, 1)]

DIAGS = [(-1, -1), (-1, 1), (1, -1), (1, 1)]
ORTHO = [(-1, 0), (1, 0), (0, -1), (0, 1)]


def slide(board, mines, r, c, color, dirs, min_capture_range=1, self_fire=False):
    """self_fire: the piercing pieces may deliberately shoot their OWN piece
    (never their own King) to land on that square and punch the beam through.

    A mine stops a slider dead. You may land ON the mine - and set it off - but
    you may never pass over it, so a mine blocks a rank, file or diagonal for
    movement and therefore for check as well. Mines belong to nobody: every
    mine stops every slider, including the side that laid it."""
    quiets, caps, ff = set(), set(), set()
    for dr, dc in dirs:
        for d in range(1, 8):
            nr, nc = r + dr * d, c + dc * d
            if not in_board(nr, nc):
                break
            t = board[nr][nc]
            if t is None:
                quiets.add((nr, nc))
                if (nr, nc) in mines:
                    break              # you stop on top of it
            elif is_snail(t):
                break                      # an immovable, unkillable wall
            else:
                if d >= min_capture_range:
                    if t[0] != color:
                        caps.add((nr, nc))
                    elif self_fire and t[1] != 'K':
                        ff.add((nr, nc))
                break
    return quiets, caps, ff


def self_fire_targets(board, mines, r, c, cfg):
    """Squares holding YOUR OWN piece that this piece may deliberately shoot."""
    p = board[r][c]
    if p is None or p[1] not in 'RB':
        return set()
    dirs = DIAGS if p[1] == 'B' else ORTHO
    rng = cfg['bishop_min_range'] if p[1] == 'B' else 1
    _, _, ff = slide(board, mines, r, c, p[0], dirs, rng, self_fire=True)
    return ff


def square_attacked(board, mines, cfg, sq, by_color):
    """Could `by_color` capture a piece standing on `sq`?

    Defined by actually putting a dummy piece there, which gets the awkward
    cases right for free: a Bishop inside bishop_min_range attacks nothing,
    and a Pawn attacks its diagonals but not the square straight ahead.
    """
    r0, c0 = sq
    saved = board[r0][c0]
    if saved is None:
        board[r0][c0] = opp(by_color) + 'P'
    try:
        for r in range(8):
            for c in range(8):
                p = board[r][c]
                if p is None or p[0] != by_color:
                    continue
                _, caps = _gen_raw(board, mines, r, c, cfg, None, False)
                if sq in caps:
                    return True
        return False
    finally:
        board[r0][c0] = saved


def castle_moves(board, mines, cfg, r, c, rights):
    """King-side / queen-side castling. A respawned Rook can never castle,
    because the right dies with the original Rook."""
    p = board[r][c]
    if p is None or p[1] != 'K' or not rights:
        return set()
    color = p[0]
    home = 7 if color == 'w' else 0
    if (r, c) != (home, 4):
        return set()
    if square_attacked(board, mines, cfg, (r, c), opp(color)):
        return set()                      # cannot castle out of check
    out = set()
    for side, rook_c, empties, path in (
            ('K', 7, (5, 6), (5, 6)),
            ('Q', 0, (1, 2, 3), (3, 2))):
        if not rights.get(color + side):
            continue
        rk = board[home][rook_c]
        if rk is None or rk[0] != color or rk[1] != 'R' or lives_used(rk):
            continue
        if any(board[home][x] is not None for x in empties):
            continue
        # you cannot castle over a mine either - the king stops on it
        if any((home, x) in mines for x in empties):
            continue
        if any(square_attacked(board, mines, cfg, (home, x), opp(color))
               for x in path):
            continue
        out.add((home, 6 if side == 'K' else 2))
    return out


def gen_moves(board, mines, r, c, cfg, chain_mode=None, want_ff=True,
              rights=None, ep=None, stunned=False):
    """Return (quiet_squares, capture_squares) for the piece on r,c.

    chain_mode:
      None          - normal turn
      'pawn'        - pawn continuation: diagonal captures only
      'knight'      - knight continuation: L captures + non-capturing escapes
    """
    p = board[r][c]
    if p is None or stunned:
        return set(), set()
    color, kind = p[0], p[1]

    if chain_mode is not None:
        q, caps = _gen_raw(board, mines, r, c, cfg, chain_mode, want_ff)
        # A Fortress Zone stops combo chains the same way it stops beams:
        # nothing may ENTER it mid-chain. A chain already inside continues.
        q = {d for d in q if not zone_blocks(board, (r, c), d)}
        # and a King is never taken by a chain link, wherever it started.
        caps = {d for d in caps if not zone_blocks(board, (r, c), d)
                and board[d[0]][d[1]][1] != 'K'}
        return q, caps
    q, caps = _gen_raw(board, mines, r, c, cfg, chain_mode, want_ff)
    if kind == 'K' and rights:
        q = q | castle_moves(board, mines, cfg, r, c, rights)
    if kind == 'P' and ep is not None:
        d = -1 if color == 'w' else 1
        if ep in {(r + d, c - 1), (r + d, c + 1)}:
            caps = caps | {ep}
    return q, caps


def _gen_raw(board, mines, r, c, cfg, chain_mode=None, want_ff=True):
    p = board[r][c]
    color, kind = p[0], p[1]

    if kind == 'P':
        dirn = -1 if color == 'w' else 1
        quiets, caps = set(), set()
        if chain_mode != 'pawn':
            nr = r + dirn
            if in_board(nr, c) and board[nr][c] is None:
                quiets.add((nr, c))
                start = 6 if color == 'w' else 1
                nr2 = r + 2 * dirn
                # a mine on the square in front stops the double step: the
                # pawn halts on the mine, which is the single step already
                if (r == start and in_board(nr2, c) and board[nr2][c] is None
                        and (nr, c) not in mines):
                    quiets.add((nr2, c))
        for dc in (-1, 1):
            nr, nc = r + dirn, c + dc
            if (in_board(nr, nc) and board[nr][nc]
                    and board[nr][nc][0] != color
                    and not is_snail(board[nr][nc])):
                caps.add((nr, nc))
        return quiets, caps

    if kind == 'N':
        quiets, caps = set(), set()
        for dr, dc in KNIGHT_OFFSETS:
            nr, nc = r + dr, c + dc
            if not in_board(nr, nc):
                continue
            t = board[nr][nc]
            if t is None:
                quiets.add((nr, nc))
            elif t[0] != color and not is_snail(t):
                caps.add((nr, nc))
        if chain_mode == 'knight':
            return quiets, caps          # escapes (green) + second kill (red)
        return quiets, caps

    if kind == 'B':
        q, caps, ff = slide(board, mines, r, c, color, DIAGS,
                            min_capture_range=cfg['bishop_min_range'],
                            self_fire=True)
        return (q, caps | ff) if want_ff else (q, caps)

    if kind == 'R':
        q, caps, ff = slide(board, mines, r, c, color, ORTHO, self_fire=True)
        return (q, caps | ff) if want_ff else (q, caps)

    if kind == 'Q':
        q, caps, _ = slide(board, mines, r, c, color, DIAGS + ORTHO)
        return q, caps

    if kind == 'K':
        quiets, caps = set(), set()
        for dr, dc in DIAGS + ORTHO:
            nr, nc = r + dr, c + dc
            if not in_board(nr, nc):
                continue
            t = board[nr][nc]
            if t is None:
                quiets.add((nr, nc))
            elif t[0] != color and not is_snail(t):
                caps.add((nr, nc))
        return quiets, caps

    return set(), set()


# ----------------------------------------------------------------------------
# collateral damage
# ----------------------------------------------------------------------------

def rook_collateral(board, src, dst, color, penetration, beam_range=0):
    """Squares the rook's beam destroys beyond the piece it captured.

    beam_range caps how far the beam TRAVELS past the landing square (0 =
    unlimited). Empty squares are still free, they just count against reach."""
    dr, dc = sign(dst[0] - src[0]), sign(dst[1] - src[1])
    if zone_blocks(board, src, dst):     # landed inside a zone from outside
        return []
    killed, budget = [], penetration
    r, c = dst
    steps = 0
    while budget > 0:
        steps += 1
        if beam_range and steps > beam_range:
            break
        r, c = r + dr, c + dc
        if not in_board(r, c):
            break
        if zone_blocks(board, src, (r, c)):   # beam halts at the perimeter
            break
        if board[r][c] is not None:
            if is_snail(board[r][c]):
                break                    # the beam breaks against the shell
            if board[r][c][1] == 'K':
                break                    # a King only dies to a direct hit
            killed.append((r, c))
            budget -= 1
    return killed


def bishop_collateral(board, src, dst, color, blast_range=1):
    """The three forward diagonal neighbours of the landing square.
    The blast only detonates on a capture made from `blast_range` or further -
    up close the Bishop still captures, it just does not explode."""
    if abs(dst[0] - src[0]) < blast_range:
        return []
    dr, dc = sign(dst[0] - src[0]), sign(dst[1] - src[1])
    # A blast is an area, not a line: each tile is resolved on its own. Landing
    # inside a Fortress Zone no longer cancels the whole detonation - shielded
    # tiles survive, unshielded neighbours still die.
    offsets = [(dr, dc), (dr, -dc), (-dr, dc)]   # ahead, and the two laterals
    killed = []
    for od, oc in offsets:
        r, c = dst[0] + od, dst[1] + oc
        if (in_board(r, c) and board[r][c] is not None
                and board[r][c][1] != 'K' and not is_snail(board[r][c])
                and not zone_blocks(board, src, (r, c))):
            killed.append((r, c))
    return killed


def blast_mine_hits(board, mines, src, dst, cfg):
    """Mines set off by a Bishop's blast.

    An explosion sets a mine off; a beam does not. The Rook's beam flies over
    a mine and leaves it sitting there, but anything inside a Bishop's
    detonation goes up with it - which is the only way to clear a mine off a
    line without walking a piece onto it.

    The zone check below can never actually fire: a mine is never laid inside
    a dome, and sweep_mines() clears any mine a moving dome engulfs at the end
    of every turn, so no mine is ever standing on a shielded tile. It is kept
    only so this function stays correct on its own if that sweep ever changes.
    There is no "dome-protected mine" rule."""
    if not mines:
        return []
    p = board[src[0]][src[1]]
    if p is None or p[1] != 'B':
        return []                       # only the Bishop explodes
    if abs(dst[0] - src[0]) < cfg['bishop_blast_range']:
        return []
    dr, dc = sign(dst[0] - src[0]), sign(dst[1] - src[1])
    hits = []
    for od, oc in [(dr, dc), (dr, -dc), (-dr, dc)]:
        r, c = dst[0] + od, dst[1] + oc
        if (in_board(r, c) and (r, c) in mines
                and not zone_blocks(board, src, (r, c))):
            hits.append((r, c))
    return hits


def collateral_for(board, src, dst, cfg):
    p = board[src[0]][src[1]]
    if p is None:
        return []
    if p[1] == 'R':
        return rook_collateral(board, src, dst, p[0], cfg['rook_penetration'],
                               cfg.get('rook_beam_range', 0))
    if p[1] == 'B':
        return bishop_collateral(board, src, dst, p[0],
                                 cfg.get('bishop_blast_range', 1))
    return []


# ----------------------------------------------------------------------------
# check / checkmate
#
# A King can only be taken by a DIRECT capture, so beams, blasts and chain
# links are irrelevant here. Check is therefore ordinary attack detection.
# If bishop_min_range is set above 1, a Bishop closer than that gives no check.
# ----------------------------------------------------------------------------

def gives_check(board, mines, cfg, color, pinned=()):
    """Can `color` capture the enemy King with a direct first capture?
    `pinned` holds squares whose piece cannot move on its next turn."""
    ek = king_pos(board, opp(color))
    if ek is None:
        return False
    for r in range(8):
        for c in range(8):
            p = board[r][c]
            if p is None or p[0] != color or (r, c) in pinned:
                continue
            _, caps = gen_moves(board, mines, r, c, cfg, want_ff=False)
            if ek in caps:
                return True
    return False


def in_check(board, mines, cfg, color):
    return gives_check(board, mines, cfg, opp(color))


def king_open(game, color):
    """Could `color`'s King really be captured on the opponent's next turn? A
    piece that a mine still holds then is no threat."""
    foe = opp(color)
    when = game.plies if game.turn == foe else game.plies + 1
    pinned = [sq for sq, until in game.stunned.items() if when < until]
    return gives_check(game.board, game.mines, game.cfg, foe, pinned)


def _chain_escapes(game, color, depth=0):
    """Depth-first over an open combo: can this chain finish safely?"""
    if game.winner == color:
        return True
    if not king_open(game, color):
        return True                      # stopping the chain here is legal
    if game.chain is None or depth > 3:
        return False
    sq, mode = game.chain['sq'], game.chain['mode']
    q, caps = gen_moves(game.board, game.mines, *sq, game.cfg, mode)
    for dst in list(caps) + list(q):
        snap = game.snapshot()
        game.apply(sq, dst)
        ok = _chain_escapes(game, color, depth + 1)
        game.restore(snap)
        if ok:
            return True
    return False


def legal_moves(game, color):
    """Every (src, dst) that `color` may play.

    The game is won by taking the King, so nothing here protects yours: moving
    into check, or ignoring one, is allowed and simply loses him."""
    out = []
    # A piece respawned this turn arrives from off the board, so it may not
    # step into any Fortress Zone yet - not even one it was placed inside.
    # Without this, a respawn could take the King before the opponent ever
    # had a turn.
    domes = fortress(game.board, 'w') | fortress(game.board, 'b')
    for r in range(8):
        for c in range(8):
            p = game.board[r][c]
            if p is None or p[0] != color:
                continue
            q, caps = gen_moves(game.board, game.mines, r, c, game.cfg,
                                rights=game.rights, ep=game.ep,
                                stunned=game.is_stunned((r, c)))
            for dst in q | caps:
                if (r, c) == game.fresh and dst in domes:
                    continue
                out.append(((r, c), dst))
    return out


def _is_safe(game, color, src, dst):
    snap = game.snapshot()
    game.apply(src, dst)
    ok = _chain_escapes(game, color)
    game.restore(snap)
    return ok


def safe_moves(game, color):
    """The legal moves that do not leave your own King open to capture. When
    there are none, and no respawn helps, it is checkmate."""
    return [m for m in legal_moves(game, color) if _is_safe(game, color, *m)]


def has_safe_move(game, color):
    return any(_is_safe(game, color, *m) for m in legal_moves(game, color))


def saving_respawns(game, color, first=False):
    """Respawns that leave a safe move to play, for a side that has none. The
    new piece may block, or move off its square to block or capture."""
    out = []
    for kind in sorted(set(game.dead[color])):
        if not game.can_respawn(kind):
            continue
        for sq in sorted(game.respawn_squares()):
            snap = game.snapshot()
            game.respawn(kind, *sq)
            blocked = not king_open(game, color)
            ok = any(_is_safe(game, color, a, b)
                     for a, b in legal_moves(game, color)
                     if blocked or a == sq)
            game.restore(snap)
            if ok:
                out.append((kind, sq))
                if first:
                    return out
    return out


def pinned_out(game, color):
    """True when `color` has no legal move ONLY because its pieces are pinned
    by mines."""
    if not game.stunned:
        return False
    freed = {sq: until for sq, until in game.stunned.items()}
    game.stunned = {}
    try:
        return bool(legal_moves(game, color))
    finally:
        game.stunned = freed


def status(game, color):
    """'check', 'checkmate', 'pinned', 'blocked' or None for the side to move.

    'check' is a warning, not a restriction: the King can be taken next turn.
    'checkmate' means he will be, whatever `color` does - every move, with or
    without a respawn first, leaves him open. 'pinned' (every move is mined
    shut) and 'blocked' (no move at all) both just pass the turn."""
    checked = king_open(game, color)
    if (game.chain or has_safe_move(game, color)
            or saving_respawns(game, color, first=True)):
        return 'check' if checked else None
    if checked or legal_moves(game, color):
        return 'checkmate'
    if pinned_out(game, color):
        return 'pinned'
    return 'blocked'


# ----------------------------------------------------------------------------
# game state
# ----------------------------------------------------------------------------

class Game:
    def __init__(self, cfg):
        self.cfg = cfg
        self.reset()

    def reset(self):
        self.board = start_board()
        self.turn = 'w'
        self.cp = {'w': 0, 'b': 0}
        self.dead = {'w': [], 'b': []}
        self.winner = None
        self.chain = None          # {'sq':(r,c), 'kills':int, 'mode':str}
        self.respawns_used = 0
        self.fresh = None          # square of the piece respawned this turn
        self.log = []
        self.score = {c: {'kills': 0, 'value': 0, 'ff': 0, 'best': 0}
                      for c in 'wb'}
        self.turn_kills = 0
        self.spawned = {'w': 0, 'b': 0}   # respawns made, drives the surcharge
        self.rights = {'wK': True, 'wQ': True, 'bK': True, 'bQ': True}
        self.ep = None                    # en-passant target square, one turn
        self.history = []
        self.draw_reason = None
        self.last_deaths = []      # (r, c, piece) killed by the last action
        self.plies = 0             # half-moves played this game
        self.snails_out = False    # have the snails arrived yet?
        self.snail_clock = 0       # half-moves since they last crawled
        self.snail_crawls = 0      # how many times they have crawled
        self.spawn_at = None       # ply they arrive; None = use the setting
        self.mines = {}            # (r, c) -> colour that laid it
        self.stunned = {}          # (r, c) -> ply until which it cannot move

    def snapshot(self):
        return {
            'board': [row[:] for row in self.board],
            'turn': self.turn,
            'cp': dict(self.cp),
            'dead': {k: list(v) for k, v in self.dead.items()},
            'winner': self.winner,
            'chain': dict(self.chain) if self.chain else None,
            'respawns_used': self.respawns_used,
            'fresh': self.fresh,
            'log': list(self.log),
            'score': {k: dict(v) for k, v in self.score.items()},
            'turn_kills': self.turn_kills,
            'spawned': dict(self.spawned),
            'rights': dict(self.rights),
            'ep': self.ep,
            'history': list(self.history),
            'draw_reason': self.draw_reason,
            'last_deaths': list(self.last_deaths),
            'plies': self.plies,
            'snails_out': self.snails_out,
            'snail_clock': self.snail_clock,
            'snail_crawls': self.snail_crawls,
            'spawn_at': self.spawn_at,
            'mines': dict(self.mines),
            'stunned': dict(self.stunned),
        }

    def restore(self, s):
        self.board = s['board']
        self.turn = s['turn']
        self.cp = s['cp']
        self.dead = s['dead']
        self.winner = s['winner']
        self.chain = s['chain']
        self.respawns_used = s['respawns_used']
        self.fresh = s.get('fresh')
        self.log = s['log']
        self.score = s['score']
        self.turn_kills = s['turn_kills']
        self.spawned = s['spawned']
        self.rights = s['rights']
        self.ep = s['ep']
        self.history = s['history']
        self.draw_reason = s['draw_reason']
        self.last_deaths = s['last_deaths']
        self.plies = s['plies']
        self.snails_out = s['snails_out']
        self.snail_clock = s['snail_clock']
        self.snail_crawls = s['snail_crawls']
        self.spawn_at = s['spawn_at']
        self.mines = s['mines']
        self.stunned = s['stunned']

    # -- helpers ------------------------------------------------------------

    def kill(self, r, c, attacker_kind, attacker_color):
        """Remove a piece and settle the CP. Returns a log fragment."""
        victim = self.board[r][c]
        if victim is None or is_snail(victim):
            return ""
        self.board[r][c] = None
        # The pin belongs to the piece that set the mine off, not to the
        # ground. Kill that piece and the pin dies with it - whatever takes
        # its place arrives free.
        self.stunned.pop((r, c), None)
        self.last_deaths.append((r, c, victim))
        if lives_used(victim) < self.cfg.get('revivals', 1) and victim[1] != 'K':
            self.dead[victim[0]].append(victim[1:])
        if victim[1] == 'K':
            self.winner = attacker_color
        if victim[0] == attacker_color:
            # friendly fire earns nothing and costs nothing - the body is the price
            self.score[attacker_color]['ff'] += 1
            return f" [FF {NAME[victim[1]]}]"
        gain = 2 if attacker_kind == 'Q' else 1
        self.cp[attacker_color] += gain
        self.score[attacker_color]['kills'] += 1
        self.score[attacker_color]['value'] += VALUE[victim[1]]
        self.turn_kills += 1
        return f" x{NAME[victim[1]]}"

    def pawn_chain_left(self):
        if self.chain is None or self.chain['mode'] != 'pawn':
            return 0
        return self.cfg['pawn_chain'] - self.chain['kills']

    # -- the one entry point the GUI uses -----------------------------------

    def apply(self, src, dst):
        """Move/capture from src to dst. Assumes it was offered as legal."""
        board = self.board
        self.last_deaths = []
        p = board[src[0]][src[1]]
        color, kind = p[0], p[1]
        target = board[dst[0]][dst[1]]
        is_capture = target is not None
        line = f"{'W' if color=='w' else 'B'} {NAME[kind]} {sq_name(*src)}"
        line += ("x" if is_capture else "-") + sq_name(*dst)

        # en passant: the victim stands beside the destination, not on it
        ep_victim = None
        if kind == 'P' and dst == self.ep and target is None and dst[1] != src[1]:
            ep_victim = (src[0], dst[1])
            is_capture = True
            line = line.replace('-', 'x') + " e.p."

        # castling
        castle = None
        if kind == 'K' and abs(dst[1] - src[1]) == 2:
            home = dst[0]
            castle = ((home, 7), (home, 5)) if dst[1] == 6 else ((home, 0), (home, 3))
            line = "O-O" if dst[1] == 6 else "O-O-O"

        collateral = collateral_for(board, src, dst, self.cfg) if (
            is_capture and ep_victim is None) else []
        # an explosion sets mines off; a beam flies over them
        mine_hits = blast_mine_hits(board, self.mines, src, dst, self.cfg) if (
            is_capture and ep_victim is None) else []

        # primary
        if ep_victim:
            line += self.kill(ep_victim[0], ep_victim[1], kind, color)
        elif is_capture:
            line += self.kill(dst[0], dst[1], kind, color)
        board[dst[0]][dst[1]] = p
        board[src[0]][src[1]] = None
        if castle:
            (rr, rc), (nr, nc) = castle
            board[nr][nc] = board[rr][rc]
            board[rr][rc] = None

        # splash / beam
        for (r, c) in collateral:
            line += self.kill(r, c, kind, color)

        # mines inside the blast go up with it, harmlessly - a mine has no
        # bite of its own, so all this does is clear the square
        for mh in mine_hits:
            if self.mines.pop(mh, None) is not None:
                self.stunned.pop(mh, None)
                line += f" [mine on {sq_name(*mh)} detonated]"

        # a pawn that captures leaves a mine on the square it just vacated -
        # never inside a Fortress Zone, which is mine-proof
        if (kind == 'P' and is_capture and self.mines_on()
                and src not in self.mines and board[src[0]][src[1]] is None
                and not self.in_any_dome(src)):
            self.mines[src] = color
            line += f" [mine left on {sq_name(*src)}]"

        # and whatever just landed may have stepped on one
        line += self.trigger_mine(dst, board[dst[0]][dst[1]])

        # castling rights and the en-passant window
        if kind == 'K':
            self.rights[color + 'K'] = self.rights[color + 'Q'] = False
        if kind == 'R':
            home = 7 if color == 'w' else 0
            if src == (home, 7):
                self.rights[color + 'K'] = False
            elif src == (home, 0):
                self.rights[color + 'Q'] = False
        for col in 'wb':
            h = 7 if col == 'w' else 0
            for side, cc_ in (('K', 7), ('Q', 0)):
                rk = self.board[h][cc_]
                if rk != col + 'R':
                    self.rights[col + side] = False

        self.ep = None
        if kind == 'P' and abs(dst[0] - src[0]) == 2:
            self.ep = ((src[0] + dst[0]) // 2, src[1])

        self.log.append(line)

        # ---- decide whether the turn continues --------------------------
        if self.winner:
            self.chain = None
            return

        # promotion ends the turn on the spot
        if kind == 'P' and (dst[0] == 0 or dst[0] == 7):
            self.board[dst[0]][dst[1]] = (color + self.cfg['promote_to']
                                          + 'x' * lives_used(p))
            self.log.append(f"   promotes to {NAME[self.cfg['promote_to']]} - turn ends")
            self.end_turn()
            return

        if not is_capture:
            self.end_turn()
            return

        prev_kills = self.chain['kills'] if self.chain else 0

        if kind == 'P':
            kills = prev_kills + 1
            if not self.mines_on() and kills < self.cfg['pawn_chain']:
                _, caps = gen_moves(board, self.mines, dst[0], dst[1],
                                    self.cfg, 'pawn')
                if caps:
                    self.chain = {'sq': dst, 'kills': kills, 'mode': 'pawn'}
                    return
            self.end_turn()
            return

        if kind == 'N':
            if prev_kills == 0:
                q, caps = gen_moves(board, self.mines, dst[0], dst[1],
                                    self.cfg, 'knight')
                if q or caps:
                    self.chain = {'sq': dst, 'kills': 1, 'mode': 'knight'}
                    return
            self.end_turn()
            return

        self.end_turn()

    def respawn_cost(self, kind, color=None):
        color = color or self.turn
        return (self.cfg['cost'][kind[0]]
                + self.cfg.get('respawn_surcharge', 0) * self.spawned[color])

    def respawn(self, kind, r, c):
        color = self.turn
        cost = self.respawn_cost(kind)
        self.cp[color] -= cost
        self.dead[color].remove(kind)
        self.board[r][c] = color + kind + 'x'
        self.log.append(f"{'W' if color=='w' else 'B'} respawns {NAME[kind[0]]} "
                        f"at {sq_name(r,c)} (-{cost} CP)")
        self.respawns_used += 1
        self.spawned[color] += 1
        self.fresh = (r, c)
        # Arriving on a mine sets it off: the piece cannot move this turn and
        # is free again on its owner's next one.
        if (r, c) in self.mines:
            del self.mines[(r, c)]
            self.stunned[(r, c)] = self.plies + 1
            self.log.append(f"   [MINE - {NAME[kind[0]]} pinned until next turn]")

    def can_respawn(self, kind, color=None):
        color = color or self.turn
        if kind not in self.dead[color]:
            return False
        if self.cp[color] < 0:
            return False                    # locked while in debt
        if self.cp[color] < self.respawn_cost(kind, color):
            return False
        if (color == self.turn
                and self.respawns_used >= self.cfg['respawns_per_turn']):
            return False
        return True

    def respawn_squares(self):
        color = self.turn
        rows = (7, 6) if color == 'w' else (0, 1)
        return {(r, c) for r in rows for c in range(8)
                if self.board[r][c] is None}

    def snail_positions(self):
        return {self.board[r][c]: (r, c) for r in range(8) for c in range(8)
                if is_snail(self.board[r][c])}

    def in_any_dome(self, sq):
        """A Fortress Zone is mine-proof: nothing can be laid inside one, and
        anything already there is destroyed the moment a king comes near."""
        return sq in fortress(self.board, 'w') or sq in fortress(self.board, 'b')

    def sweep_mines(self):
        """Kings detonate mines harmlessly just by walking up to them. Any mine
        inside a 3x3 dome is gone - nobody is pinned, it simply goes off."""
        if not self.mines:
            return []
        gone = [sq for sq in self.mines if self.in_any_dome(sq)]
        for sq in gone:
            del self.mines[sq]
        if gone:
            self.log.append("   . mine"
                            + ("s" if len(gone) > 1 else "")
                            + " cleared by a king at "
                            + ", ".join(sq_name(*sq) for sq in sorted(gone)))
        return gone

    def mines_on(self):
        """Mine mode replaces the pawn's capture chain. Mines are unlimited:
        any setting above 0 just means on."""
        return self.cfg.get('pawn_mines', 3) > 0

    def is_stunned(self, sq):
        return self.plies < self.stunned.get(sq, -1)

    def trigger_mine(self, sq, piece):
        """A piece has stepped on a mine. It is pinned for one of its turns.

        Snails crawl straight over - nothing stops them. Kings detonate a mine
        harmlessly just by reaching it, which is the same rule that keeps mines
        out of a Fortress Zone: a king is never pinned.
        """
        if sq not in self.mines or piece is None or is_snail(piece):
            return ""
        if piece[1] == 'K':
            del self.mines[sq]
            return f" [mine cleared by the {NAME['K']}]"
        del self.mines[sq]
        self.stunned[sq] = self.plies + 3      # it misses its very next turn
        return f" [MINE - {NAME[piece[1]]} pinned for a turn]"

    def snail_spawn_ply(self):
        """The half-move the snails arrive on. 0 disables them entirely."""
        if self.spawn_at is not None:
            return self.spawn_at
        return self.cfg.get('sudden_death_ply', 160)

    def snails_enabled(self):
        return self.snail_spawn_ply() > 0

    def snail_period(self):
        """Half-moves between crawls. It is a snail: by default this never
        changes. At a period of 2 it moves at exactly the speed of a running
        king, so fleeing holds it off but never shakes it - you have to keep
        running, and the board has corners."""
        base = self.cfg.get('snail_period', 2)
        step = self.cfg.get('snail_accel', 6)
        if step <= 0:
            return base
        return max(1, base - self.snail_crawls // step)

    def snails_due_in(self):
        """Half-moves until the snails arrive, or until they next crawl."""
        if not self.snails_out:
            return max(0, self.snail_spawn_ply() - self.plies)
        return max(0, self.snail_period() - self.snail_clock)

    def spawn_snails(self):
        """Sudden death: the snails arrive and eat whatever is standing there."""
        self.snails_out = True
        self.snail_clock = 0
        for tag, (r, c) in SNAIL_START.items():
            victim = self.board[r][c]
            if victim is not None and not is_snail(victim):
                self.board[r][c] = None
                if victim[1] == 'K':
                    self.winner = opp(victim[0])
                elif lives_used(victim) < self.cfg.get('revivals', 1):
                    self.dead[victim[0]].append(victim[1:])
            self.board[r][c] = tag
        self.log.append("   ~ SUDDEN DEATH - the snails arrive at a5 and h4")

    def advance_snails(self):
        """One step each, straight at the king they hunt. Nothing stops them.

        Whatever is standing on the square they enter is eaten - it goes to
        its owner's graveyard, but nobody scores a Command Point for it.
        """
        eaten = []
        kings_eaten = []
        self.snail_crawls += 1
        for tag, (r, c) in sorted(self.snail_positions().items()):
            target = king_pos(self.board, tag[1])
            if target is None:
                continue
            nr = r + sign(target[0] - r)
            nc = c + sign(target[1] - c)
            if not in_board(nr, nc) or (nr, nc) == (r, c):
                continue
            victim = self.board[nr][nc]
            if is_snail(victim):
                continue                       # snails do not eat each other
            if victim is not None:
                self.board[nr][nc] = None
                self.stunned.pop((nr, nc), None)     # the pin dies with it
                eaten.append((nr, nc, victim))
                if victim[1] == 'K':
                    kings_eaten.append(victim[0])
                elif (lives_used(victim) < self.cfg.get('revivals', 1)):
                    self.dead[victim[0]].append(victim[1:])
            self.board[r][c] = None
            self.board[nr][nc] = tag

        # The snails crawl at the same moment, so both kings can fall on the
        # same step. One dead king is a win; two is a draw - it cannot be a
        # win for whichever snail the loop happened to visit last.
        if len(kings_eaten) >= 2:
            self.draw_reason = "both kings eaten on the same crawl"
            self.log.append("THE SNAILS REACH BOTH KINGS AT ONCE - draw")
        elif kings_eaten:
            loser = kings_eaten[0]
            self.winner = opp(loser)
            self.log.append(
                f"THE SNAIL REACHES THE "
                f"{'WHITE' if loser == 'w' else 'BLACK'} KING - "
                f"{'Black' if loser == 'w' else 'White'} wins")

        if not self.winner and not self.draw_reason:
            where = ", ".join(sq_name(*p) for p in
                              sorted(self.snail_positions().values()))
            if eaten:
                names = ", ".join(f"{NAME[v[1]]} on {sq_name(r, c)}"
                                  for r, c, v in eaten)
                self.log.append(f"   ~ snails crawl to {where}, eating {names}")
            else:
                self.log.append(f"   ~ snails crawl to {where}")
        return eaten

    def insufficient_material(self):
        """Neither side can force mate and nobody can afford reinforcements.
        K vs K, and K+minor vs K. A Rook or Queen can still mate, so those
        do NOT count as insufficient."""
        for col in 'wb':
            if any(self.can_respawn(k, col) for k in set(self.dead[col])):
                return False
        for col in 'wb':
            minors = 0
            for r in range(8):
                for c in range(8):
                    pc = self.board[r][c]
                    if pc is None or pc[0] != col or pc[1] == 'K':
                        continue
                    if pc[1] in 'PRQ':
                        return False
                    minors += 1
            if minors > 1:
                return False
        return True

    def position_key(self):
        return (tuple(tuple(row) for row in self.board), self.turn,
                self.cp['w'], self.cp['b'],
                tuple(sorted(self.dead['w'])), tuple(sorted(self.dead['b'])))

    def end_turn(self):
        sc = self.score[self.turn]
        sc['best'] = max(sc['best'], self.turn_kills)
        self.turn_kills = 0
        self.chain = None
        self.respawns_used = 0
        self.fresh = None
        self.turn = opp(self.turn)
        self.plies += 1
        self.sweep_mines()
        if self.snails_out:
            self.snail_clock += 1
        elif self.snails_enabled() and self.plies >= self.snail_spawn_ply():
            self.spawn_snails()
        if self.snails_out:
            pass                       # the snails will resolve this
        elif self.insufficient_material():
            self.draw_reason = "insufficient material"
            self.log.append("DRAW - insufficient material")
        if not self.cfg.get('repetition_draw', 0):
            return                     # only the normal-chess control uses it
        key = self.position_key()
        self.history.append(key)
        if self.history.count(key) >= 3:
            self.draw_reason = "threefold repetition"
            self.log.append("DRAW - threefold repetition")


# ----------------------------------------------------------------------------
# bot
# ----------------------------------------------------------------------------

BOT_LEVELS = ('off', 'random', 'greedy', 'careful')
BOT_STEP_MS = 620      # pause between the links of a bot's combo


def swing(game, src, dst):
    """Material this capture wins, collateral and friendly fire included."""
    b = game.board
    mover = b[src[0]][src[1]]
    tgt = b[dst[0]][dst[1]]
    total = 0.0
    if tgt is not None:
        total += 999 if tgt[1] == 'K' else VALUE[tgt[1]]
        if tgt[0] == mover[0]:
            total = -VALUE[tgt[1]] * 1.5
    for (r, c) in collateral_for(b, src, dst, game.cfg):
        v = b[r][c]
        if v[0] == mover[0]:
            total -= VALUE[v[1]] * 1.5
        else:
            total += VALUE[v[1]]
    return total


def snail_pressure(game, color):
    """How badly `color`'s king is menaced by the snail hunting it.

    Nothing can stop a snail, so the only defence is distance. Being one step
    away when it is about to crawl is simply losing.
    """
    if not game.snails_out:
        return 0.0
    k = king_pos(game.board, color)
    if k is None:
        return 0.0
    worst = 0.0
    for tag, pos in game.snail_positions().items():
        if tag[1] != color:
            continue
        d = max(abs(pos[0] - k[0]), abs(pos[1] - k[1]))
        if d <= 1 and game.snails_due_in() <= 1:
            worst = max(worst, 900.0)      # it eats you next crawl
        else:
            # the king outruns a snail only if it keeps moving early, so the
            # penalty has to outweigh ordinary material from a long way off
            worst = max(worst, 300.0 / (d * d))
    return worst


def mine_value(game, src, dst):
    """A pawn capture that leaves a mine behind is worth a little extra - it
    is free area denial, and the square it vacates is usually the one the
    enemy wants back."""
    if not game.mines_on():
        return 0.0
    pc = game.board[src[0]][src[1]]
    if pc is None or pc[1] != 'P':
        return 0.0
    if game.board[dst[0]][dst[1]] is None:
        return 0.0
    if game.in_any_dome(src):
        return 0.0
    return 0.6


def mine_risk(game, src, dst):
    """A known mine is a tempo loss, so the bot walks around one unless the
    capture is clearly worth a turn."""
    if dst in game.mines and not is_snail(game.board[src[0]][src[1]]):
        pc = game.board[src[0]][src[1]]
        return 6.0 if pc is not None and pc[1] == 'K' else 2.5
    return 0.0


def best_reply(game, color):
    """The best single capture `color` could make right now."""
    best = 0.0
    for r in range(8):
        for c in range(8):
            p = game.board[r][c]
            if p is None or p[0] != color:
                continue
            _, caps = gen_moves(game.board, game.mines, r, c, game.cfg,
                                want_ff=False,
                                ep=game.ep)
            for d in caps:
                best = max(best, swing(game, (r, c), d))
    return best


def chain_choice(game, greedy=True):
    """The bot's next link in an open combo, or None to stop here. It will not
    leave its own King open to capture if any other option exists."""
    sq, mode = game.chain['sq'], game.chain['mode']
    color = game.turn
    q, caps = gen_moves(game.board, game.mines, *sq, game.cfg, mode)
    if mode != 'knight':
        q = set()

    def safe(d):
        snap = game.snapshot()
        game.apply(sq, d)
        ok = _chain_escapes(game, color)
        game.restore(snap)
        return ok

    kills, jumps = sorted(caps), sorted(q)
    safe_kills = [d for d in kills if safe(d)]
    safe_jumps = [d for d in jumps if safe(d)]
    if safe_kills or safe_jumps:
        kills, jumps = safe_kills, safe_jumps
    elif not king_open(game, color):
        return None
    if kills:
        if not greedy:
            return random.choice(kills)
        best = max(kills, key=lambda d: swing(game, sq, d))
        if swing(game, sq, best) > 0:
            return best
    return random.choice(jumps) if jumps else None


def finish_chain(game, greedy=True):
    """Play out an open combo. Returns once the turn has ended."""
    guard = 0
    while game.chain and not game.winner and guard < 8:
        guard += 1
        d = chain_choice(game, greedy)
        if d is None:
            game.end_turn()
        else:
            game.apply(game.chain['sq'], d)


def bot_pick(game, level, legal, screened=False):
    """Choose (src, dst) for the side to move. `screened` says `legal` holds
    only safe moves already."""
    if not legal:
        return None
    colour = game.turn
    # a King left open is taken, at every level
    for src, dst in legal:
        if game.board[dst[0]][dst[1]] == opp(colour) + 'K':
            return src, dst
    if not screened:
        safe = set(safe_moves(game, colour))
        legal = [m for m in legal if m in safe] or legal
    if level == 'random':
        return random.choice(legal)
    scored = []
    for (src, dst) in legal:
        scored.append((swing(game, src, dst), (src, dst)))
    scored.sort(key=lambda t: -t[0])
    if level == 'greedy':
        scored = [(v - mine_risk(game, m[0], m[1])
                   + mine_value(game, m[0], m[1]), m) for v, m in scored]
        scored.sort(key=lambda t: -t[0])
        top = scored[0][0]
        return random.choice([m for v, m in scored if v == top]) \
            if top > 0 else random.choice(legal)

    # 'careful': look one reply ahead, on a bounded set of candidates.
    # King moves are ALWAYS in the pool - in Snail mode running away is
    # often the only move that matters, and it is never a capture.
    pool = [m for _, m in scored[:14]]
    board = game.board
    for m in legal:
        src = m[0]
        pc = board[src[0]][src[1]]
        if pc is not None and pc[1] == 'K' and m not in pool:
            pool.append(m)
    for m in legal:
        if m not in pool and len(pool) < 28:
            pool.append(m)
    best_val, best_moves = None, []
    for (src, dst) in pool:
        snap = game.snapshot()
        gain = swing(game, src, dst)
        game.apply(src, dst)
        finish_chain(game)
        won = game.winner == colour
        risk = 0.0 if won else best_reply(game, opp(colour))
        slime = 0.0 if won else snail_pressure(game, colour)
        game.restore(snap)
        val = (999 if won else gain - risk - slime
               - mine_risk(game, src, dst) + mine_value(game, src, dst))
        if best_val is None or val > best_val:
            best_val, best_moves = val, [(src, dst)]
        elif val == best_val:
            best_moves.append((src, dst))
    return random.choice(best_moves)




def bot_respawn(game):
    """Bring back the most valuable affordable piece. Respawning is free. If
    only a respawn saves the King, that comes first."""
    color = game.turn

    def pick(options):
        best = max(VALUE[k[0]] for k, _ in options)
        return random.choice([o for o in options if VALUE[o[0][0]] == best])

    kinds = [k for k in sorted(set(game.dead[color])) if game.can_respawn(k)]
    squares = sorted(game.respawn_squares())
    if not kinds or not squares:
        return False
    if not has_safe_move(game, color):
        saves = saving_respawns(game, color)
        if saves:
            kind, sq = pick(saves)
            game.respawn(kind, *sq)
            return True
    # a mined square costs the new piece its move, so use one only if forced
    squares = [sq for sq in squares if sq not in game.mines] or squares
    kind, _ = pick([(k, None) for k in kinds])
    while squares:
        sq = random.choice(squares)
        snap = game.snapshot()
        game.respawn(kind, *sq)
        if has_safe_move(game, color):
            return True
        game.restore(snap)             # it would smother its own King
        squares.remove(sq)
    return False
