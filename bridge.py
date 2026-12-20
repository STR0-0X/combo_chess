"""The only thing JavaScript is allowed to talk to.

Python owns the game: the board, the rules, the bot, the tutorial. JavaScript
owns the pixels. Everything crosses this boundary as JSON, one call per user
action - never per frame - so the cost is invisible.
"""

import json
import random

from engine import *
from lessons import LESSONS

# squares are packed as r * 8 + c, matching the renderer
def _k(rc):
    return rc[0] * 8 + rc[1]


def _rc(k):
    return (k // 8, k % 8)


DEFAULT_CFG = {
    'pawn_chain': 3,
    'pawn_mines': 3,
    'rook_penetration': 1,
    'rook_beam_range': 0,
    'bishop_min_range': 2,
    'bishop_blast_range': 3,
    'respawns_per_turn': 1,
    'revivals': 1,
    'respawn_surcharge': 0,
    'sudden_death_ply': 160,
    'snail_period': 2,
    'snail_accel': 0,
    'promote_to': 'Q',
    'cost': {'P': 2, 'N': 3, 'B': 3, 'R': 4, 'Q': 6},
}


class Session:
    """One browser tab's worth of state."""

    def __init__(self):
        self.cfg = dict(DEFAULT_CFG)
        self.cfg['cost'] = dict(DEFAULT_CFG['cost'])
        self.game = None
        self.undo_stack = []
        self.lesson = None
        self.lesson_done = False
        self.allowed = None        # in a lesson, the only moves permitted
        self.last_deaths = []

    # -- lifecycle ---------------------------------------------------------

    def new_game(self, lesson=-1):
        self.game = Game(self.cfg)
        self.undo_stack = []
        self.lesson = None if lesson < 0 else lesson
        self.lesson_done = False
        self.allowed = None
        if self.lesson is not None:
            self._load_lesson(self.lesson)
        return self.view()

    def _load_lesson(self, n):
        les = LESSONS[n]
        g = self.game
        g.reset()
        g.board = [[None] * 8 for _ in range(8)]
        for sq, pc in les['board'].items():
            r, c = 8 - int(sq[1]), FILES.index(sq[0])
            g.board[r][c] = pc
        g.turn = les.get('turn', 'w')
        if les.get('setup'):
            les['setup'](g)
        self.allowed = set()
        for a, b in les.get('allow', []):
            ar, ac = 8 - int(a[1]), FILES.index(a[0])
            br, bc = 8 - int(b[1]), FILES.index(b[0])
            self.allowed.add((ar * 8 + ac, br * 8 + bc))

    def set_cfg(self, key, value, sub=None):
        if sub:
            self.cfg['cost'][sub] = value
        else:
            self.cfg[key] = value
        if self.game is not None:
            self.game.cfg = self.cfg

    # -- reading -----------------------------------------------------------

    def view(self):
        # Re-test the lesson goal here, not at each call site: a goal can be
        # met by a snail crawl or a forfeited turn, not only by a move.
        self._check_lesson()
        g = self.game
        st = None
        legal = []
        if not g.winner and not g.draw_reason:
            st = status(g, g.turn)
            if st == 'pinned':
                g.log.append("   %s is mined shut and forfeits the turn"
                             % ('White' if g.turn == 'w' else 'Black'))
                g.end_turn()
                st = status(g, g.turn)
            if st == 'checkmate':
                g.winner = opp(g.turn)
                g.log.append("CHECKMATE - %s wins"
                             % ('White' if g.winner == 'w' else 'Black'))
                st = None
            elif st == 'stalemate':
                g.draw_reason = 'stalemate'
                g.log.append("STALEMATE - draw")
                st = None
            else:
                legal = [[_k(a), _k(b)] for a, b in legal_moves(g, g.turn)]

        tray = {}
        for col in ('w', 'b'):
            seen, slots = [], []
            for k in g.dead[col]:
                if k in seen:
                    continue
                seen.append(k)
                slots.append({
                    'k': k,
                    'n': g.dead[col].count(k),
                    'cost': g.respawn_cost(k, col),
                    'enabled': (g.turn == col and not g.winner
                                and not g.draw_reason and g.can_respawn(k)),
                })
            slots.sort(key=lambda s: 'PNBRQ'.index(s['k'][0]))
            tray[col] = slots

        return {
            'board': g.board,
            'turn': g.turn,
            'winner': g.winner,
            'draw': g.draw_reason,
            'status': st,
            'legal': legal,
            'cp': g.cp,
            'score': g.score,
            'dead': g.dead,
            'tray': tray,
            'mines': [[_k(k), v] for k, v in g.mines.items()],
            'stunned': [_k(sq) for sq, until in g.stunned.items()
                        if g.plies < until and g.board[sq[0]][sq[1]] is not None],
            'mineSupply': g.mine_supply,
            'minesOn': g.mines_on(),
            'chain': (None if not g.chain else
                      {'sq': _k(g.chain['sq']), 'mode': g.chain['mode'],
                       'kills': g.chain['kills']}),
            'log': g.log[-40:],
            'plies': g.plies,
            'snailsOut': g.snails_out,
            'snailsDueIn': g.snails_due_in(),
            'snailsEnabled': g.snails_enabled(),
            'respawnSquares': sorted(_k(s) for s in g.respawn_squares()),
            'zones': {col: sorted(_k(s) for s in fortress(g.board, col))
                      for col in ('w', 'b')},
            'canUndo': len(self.undo_stack) > 0,
            'lesson': self.lesson,
            'lessonDone': self.lesson_done,
            'lessonText': (None if self.lesson is None else
                           LESSONS[self.lesson]['text']),
            'lessonName': (None if self.lesson is None else
                           LESSONS[self.lesson]['name']),
            'lessonDoneText': (None if self.lesson is None else
                               LESSONS[self.lesson]['done']),
            'lessonCount': len(LESSONS),
            'deaths': self.last_deaths,
        }

    def moves_for(self, sq):
        """Highlights for one square: quiet moves, captures, and what each
        capture would take with it."""
        g = self.game
        r, c = _rc(sq)
        p = g.board[r][c]
        if p is None or p[0] != g.turn or is_snail(p):
            return {'quiets': [], 'caps': [], 'collateral': {},
                    'mineBlast': {}}

        mode = g.chain['mode'] if g.chain else None
        if g.chain and _k(g.chain['sq']) != sq:
            return {'quiets': [], 'caps': [], 'collateral': {},
                    'mineBlast': {}}

        q, caps = gen_moves(g.board, g.mines, r, c, g.cfg, mode, True,
                            g.rights, g.ep, g.is_stunned((r, c)))
        if mode == 'pawn':
            q = set()

        if not g.chain:
            ok = set()
            for a, b in legal_moves(g, g.turn):
                if _k(a) == sq:
                    ok.add(_k(b))
            q = {d for d in q if _k(d) in ok}
            caps = {d for d in caps if _k(d) in ok}

        if self.allowed is not None:
            permitted = {b for a, b in self.allowed if a == sq}
            q = {d for d in q if _k(d) in permitted}
            caps = {d for d in caps if _k(d) in permitted}

        coll, mine_coll = {}, {}
        for d in caps:
            hit = collateral_for(g.board, (r, c), d, g.cfg)
            if hit:
                coll[str(_k(d))] = [_k(x) for x in hit]
            # mines the blast would set off: their own field, so the preview
            # can show them without the bot counting them as kills
            mh = blast_mine_hits(g.board, g.mines, (r, c), d, g.cfg)
            if mh:
                mine_coll[str(_k(d))] = [_k(x) for x in mh]
        return {'quiets': sorted(_k(d) for d in q),
                'caps': sorted(_k(d) for d in caps),
                'collateral': coll,
                'mineBlast': mine_coll}

    # -- acting ------------------------------------------------------------

    def _record_deaths(self, mover):
        out = []
        for r, c, piece in self.game.last_deaths:
            out.append({'sq': r * 8 + c, 'piece': piece,
                        'own': piece[0] == mover})
        self.last_deaths = out
        return out

    def do_move(self, src, dst):
        g = self.game
        # A finished game takes no more moves. The UI already refuses the
        # click, but the bridge must not depend on the UI for that.
        if g.winner or g.draw_reason:
            v = self.view()
            v['event'] = {'deaths': [], 'step': 0, 'promoted': False,
                          'mined': False, 'laidMine': False}
            return v
        self.undo_stack.append(g.snapshot())
        mover = g.turn
        step = g.chain['kills'] if g.chain else 0
        sr, sc = _rc(src)
        killer = g.board[sr][sc]          # who gets the credit in the kill feed
        before = len(g.log)
        g.apply(_rc(src), _rc(dst))
        deaths = self._record_deaths(mover)
        lines = g.log[before:]
        joined = " ".join(lines)
        v = self.view()
        v['event'] = {
            'deaths': deaths,
            'killer': killer,
            'step': step,
            'promoted': 'promotes' in joined,
            'mined': ('MINE -' in joined or 'mine cleared' in joined),
            'laidMine': 'mine left' in joined,
        }
        self._check_lesson()
        v['lessonDone'] = self.lesson_done
        return v

    def do_respawn(self, kind, sq):
        g = self.game
        if g.winner or g.draw_reason:
            return self.view()
        if not g.can_respawn(kind) or _rc(sq) not in g.respawn_squares():
            return self.view()
        self.undo_stack.append(g.snapshot())
        r, c = _rc(sq)
        g.respawn(kind, r, c)
        self.last_deaths = []
        self._check_lesson()
        return self.view()

    def end_turn(self):
        g = self.game
        if not g.chain:
            return self.view()
        self.undo_stack.append(g.snapshot())
        g.end_turn()
        self.last_deaths = []
        return self.view()

    def undo(self, bots):
        """Rewind past any bot replies, back to the player's own move."""
        if not self.undo_stack:
            return self.view()
        self.game.restore(self.undo_stack.pop())
        while (self.undo_stack and bots.get(self.game.turn, 'off') != 'off'
               and not self.game.winner and not self.game.draw_reason):
            self.game.restore(self.undo_stack.pop())
        self.last_deaths = []
        return self.view()

    def tick_snails(self):
        """Crawl if the clock is up. Returns what was eaten, for the cue."""
        g = self.game
        if g.winner or g.draw_reason or not g.snails_out:
            return {'crawled': False, 'eaten': []}
        if g.snail_clock < g.snail_period():
            return {'crawled': False, 'eaten': []}
        g.snail_clock = 0
        eaten = g.advance_snails()
        return {'crawled': True,
                'eaten': [{'sq': r * 8 + c, 'piece': p} for r, c, p in eaten],
                'view': self.view()}

    # -- the bot -----------------------------------------------------------

    def bot_choose(self, level):
        """Pick the bot's move but do not play it - the renderer plays it
        through do_move so a combo animates link by link."""
        g = self.game
        if g.winner or g.draw_reason or level == 'off':
            return None
        did_respawn = False
        if not g.chain:
            did_respawn = bot_respawn(g)
        if g.chain:
            sq, mode = g.chain['sq'], g.chain['mode']
            q, caps = gen_moves(g.board, g.mines, sq[0], sq[1], g.cfg, mode)
            best = 0.0
            for d in caps:
                v = swing(g, sq, d)
                if v > best:
                    best = v
            if caps and (level == 'random' or best > 0):
                if level == 'random':
                    d = random.choice(list(caps))
                else:
                    d = max(caps, key=lambda x: swing(g, sq, x))
                return {'src': _k(sq), 'dst': _k(d), 'respawned': did_respawn}
            if mode == 'knight' and q:
                d = random.choice(list(q))
                return {'src': _k(sq), 'dst': _k(d), 'respawned': did_respawn}
            return {'endTurn': True, 'respawned': did_respawn}
        legal = legal_moves(g, g.turn)
        if not legal:
            return {'endTurn': True, 'respawned': did_respawn}
        m = bot_pick(g, level, legal)
        if m is None:
            return {'endTurn': True, 'respawned': did_respawn}
        return {'src': _k(m[0]), 'dst': _k(m[1]), 'respawned': did_respawn}

    # -- tutorial ----------------------------------------------------------

    def _check_lesson(self):
        if self.lesson is None or self.lesson_done:
            return
        try:
            if LESSONS[self.lesson]['goal'](self.game):
                self.lesson_done = True
                # The lesson has been made. Drop the restriction and hand the
                # board over: both colours, every legal move, no script. You
                # learn the piece by playing with it, not by watching one move.
                self.allowed = None
        except Exception:
            pass

    def lesson_list(self):
        return [l['name'] for l in LESSONS]


SESSION = Session()


# ---------------------------------------------------------------------------
# the flat entry points JavaScript calls; each returns a JSON string
# ---------------------------------------------------------------------------

def _j(obj):
    return json.dumps(obj)


def api_new_game(lesson=-1):
    return _j(SESSION.new_game(lesson))


def api_view():
    return _j(SESSION.view())


def api_moves_for(sq):
    return _j(SESSION.moves_for(sq))


def api_move(src, dst):
    return _j(SESSION.do_move(src, dst))


def api_respawn(kind, sq):
    return _j(SESSION.do_respawn(kind, sq))


def api_end_turn():
    return _j(SESSION.end_turn())


def api_undo(white_bot, black_bot):
    return _j(SESSION.undo({'w': white_bot, 'b': black_bot}))


def api_tick_snails():
    return _j(SESSION.tick_snails())


def api_bot_choose(level):
    return _j(SESSION.bot_choose(level))


def api_set_cfg(key, value, sub=""):
    SESSION.set_cfg(key, value, sub or None)
    return _j(True)


def api_get_cfg():
    return _j(SESSION.cfg)


def api_lessons():
    return _j(SESSION.lesson_list())
