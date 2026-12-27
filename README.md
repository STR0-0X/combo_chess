# Combo Chess

**Chess, but every capture is an explosion and nothing stays dead.**

### ▶ [Play it in your browser](https://str0-0x.github.io/combo_chess/)

Every piece moves exactly as it does in chess. What changes is what happens when
a piece kills — pawns leave mines behind, rooks fire beams that punch through
bodies, bishops land on their victim and detonate. Kills bank points you spend
to bring your dead back, once each. And if a game drags on too long, two
immortal snails arrive and crawl straight at the kings until somebody loses.

The rules are written in Python, and that is the Python that runs when you play:
the page loads a 440&nbsp;KB MicroPython interpreter compiled to WebAssembly,
hands it `engine.py`, and from then on Python owns the game while JavaScript
only draws it. There is one version of this game and one implementation of its
rules.

![a game in progress](docs/board.png)

---

## Why this exists

I find regular chess boring. I wanted a faster, more fun version of it — one
where a game doesn't crawl, where a capture is an event instead of a bookkeeping
entry, and where losing a piece isn't the end of the story. Everything here is
in service of that: the explosions, the respawns, and the snails that walk in to
end a game that has gone on too long.

It is still chess underneath. Every piece moves exactly as you already know. You
don't have to learn a new game, only what happens when you take something.

---

## The short version

| Piece | What it does |
|---|---|
| **Pawn** | Doesn't chain — it *mines*. Every capture leaves one behind. Mines stop sliders dead and pin whatever lands on them, whoever laid them. |
| **Knight** | After a capture, either kill again or leap away to safety. |
| **Bishop** | Captures at any distance. From three squares out he lands on his victim and destroys the three diagonal tiles ahead. |
| **Rook** | Lands on what it kills; the beam carries through one more body. Empty squares are free. |
| **Queen** | No tricks. Her kills bank double. |
| **King** | Projects a 3×3 dome that stops beams, blasts and chains at its edge. |

Want to learn by playing instead of reading? The in-game **Tutorial** is eight
rigged boards — pawn, knight, bishop, rook, friendly fire, the dome,
reinforcements, the snail. Each one walks you through a single move that shows
the piece off, then hands you the board: both colours, every legal move, no
script. Try the thing out, break it, move on when you want.
# How to play

Standard board, standard pieces, standard starting position.

## The goal

Checkmate the enemy King, exactly as in chess. There is no capturing your way to
victory — the King must be trapped.

The one other way to lose: **if a snail reaches your King, you lose on the
spot.** See *Sudden death* below.

## Your turn

Each turn you may do **both** of these, in this order:

1. **Respawn** one dead piece — optional, and free: it does not use your move
2. **Move** one piece

You must make a move. Respawning alone does not end a turn.

## The pieces

### Pawn — Minelayer

Moves and captures as normal, and that is all it does in a fight. What a pawn
has instead is **mines**.

**A pawn that captures leaves a mine on the square it came from.** It happens
automatically, every time — there is no limit. A pawn that merely advances
lays nothing.

A mine is visible to both players and stays until something sets it off.
**Mines belong to nobody** — they are drawn identically and every mine is just
as dangerous to the side that laid it.

A mine does two things.

**It stops a slider dead.** A rook, bishop or queen whose path crosses a mine
halts on top of it and cannot continue past. You may land on a mine; you may
never walk over one, and nothing checks through one either. A knight jumps
clean over. A pawn can step onto a mine but cannot double-step past one, and
neither king can castle across one.

**It pins whatever lands on it.** The piece cannot move on its very next turn.
The mine is spent. The piece is not captured or disabled otherwise; it still
defends, still attacks, and can still be taken.

The pin belongs to the **piece**, not to the square. Kill a pinned piece and
the pin dies with it — whatever takes its place arrives free, whether it
captured the piece, blew it up as collateral, or was a snail that ate it.

**A Fortress Zone nullifies mines outright.** None is ever laid inside one, and
a king **clears every mine his dome covers** the moment he walks up to it —
harmlessly, pinning nobody. The sweep runs at the end of every turn, so a mine
and a dome never share a square.

**Explosions set mines off; beams don't.** A mine caught in a Bishop's blast
goes up with it and the square is cleared. A Rook's beam flies straight over a
mine and leaves it where it is. A detonated mine harms nothing — a mine has no
bite of its own.

Mines and Fortress Zones don't mix. **A mine can never be laid inside a dome**,
and any mine a king comes within one square of **detonates harmlessly** — no
pin, the mine is simply gone. Kings are minesweepers, and a king can never be
pinned by one.

Two more things to remember: **snails crawl straight over mines**, which do not
slow them at all. And if every legal move you have is mined shut, that is not a
stalemate — you forfeit the turn and play passes to your opponent.

If a pawn reaches the last rank it promotes immediately and **the turn ends**.

### Knight — Tactical Vault

Moves and captures as normal. **On a capture, it may either:**

- make a second L-jump capture, **or**
- make a non-capturing L-jump to escape

Either option ends the turn. You may also decline both and stop.

### Bishop — Mortar

Moves and captures as normal along the diagonals, any distance.

- **1 or 2 squares:** captures normally.
- **3+ squares:** captures, lands on the victim's square, and **destroys the
  three diagonal tiles ahead of the landing square** — the one straight ahead
  and the two to either side. Friend or foe.

### Rook — Piercing Beam

Moves as normal. On a capture it lands on the victim's square and the beam
**continues through one more body** behind it, killing it.

Empty squares cost the beam nothing — it travels as far as the line allows.
Only bodies slow it down. The beam stops at the board edge or at a Fortress
Zone perimeter.

### Queen — Battery

Moves and captures as normal. No combo, no beam, no blast.
**Her kills bank 2 Command Points instead of 1.**

### King — Commander

Moves as normal, one square. Projects the Fortress Zone.

## The Fortress Zone

The King projects a **3×3 aura** on himself and the eight squares around him.

**Nothing may enter the zone from outside.** Rook beams stop at the perimeter.
Bishop blast tiles inside the zone are spared. Combo chains cannot step across
the boundary. This applies to *both* Fortress Zones and to *whoever* fired — so
your own beam is stopped by your own King's pocket.

Anything that starts inside a zone works normally, and may leave it freely.

**What the zone does not stop:**

- An ordinary capture. Any piece may walk in and take one target per turn, so
  guards must be picked off one at a time.
- Check. A King in the line of an enemy Rook is in check regardless.

A Bishop that lands *inside* a zone still detonates — each blast tile is
resolved on its own, so unshielded neighbours die and shielded ones don't.

## Friendly fire

Beams and blasts do not care whose pieces they hit. **A body is a body.**

The Rook and the Bishop may also **deliberately target their own piece** —
sacrificing a pawn to punch the beam through into something worth more. They may
never target their own King.

Killing your own piece earns no CP and costs none.

**A King can only ever be taken by a direct capture** — never by a beam, a
blast, or a chain link, in either direction.

## Command Points and respawning

| Event | CP |
|---|---|
| Kill | +1 |
| Kill made by your Queen | +2 |
| Friendly piece killed | 0 |

CP is a running bank. It does not reset when you lose a piece.

**Respawning** places a dead piece on **any empty square in your own first two
ranks**. It is a free action — you still move that turn. One respawn per turn.
**On the turn it arrives, a respawned piece may not move into a Fortress Zone** —
any zone, even one it was placed inside. From the next turn it is an ordinary
piece.
Drag the piece from the tray beside the board; unaffordable pieces are greyed
out.

| Piece | Cost |
|---|---|
| Pawn | 2 |
| Knight | 3 |
| Bishop | 3 |
| Rook | 4 |
| Queen | 6 |

**Each piece can only come back once.** A revived piece is marked with a yellow
dot. When it dies again it is gone for the rest of the game. The King never
respawns.

## Check, checkmate, stalemate

Because the King can only be taken by a **direct** capture, check ignores every
special ability. You are in check if an enemy piece could capture your King with
an ordinary capture on its next turn.

**The Fortress Zone does not prevent check.**

You may not make a move that leaves your own King in check.

**Checkmate** — you are in check and no move *and no affordable respawn* can
save you. A respawned piece blocking the attack line is a legal escape, so mate
is harder to land here than in chess.

**Draws** — stalemate, threefold repetition, or insufficient material.
Insufficient material means neither side can force mate *and* neither can afford
a respawn: bare Kings, or a King with a single Knight or Bishop. A Rook or a
Queen can still mate, so those are not a draw. A bare King with enough CP banked
to buy a Queen is not a draw either — reinforcements count as material.

## Castling and en passant

Both work as in chess. Castling uses your whole turn, and you may not castle out
of check, through an attacked square, or into one — the Fortress Zone gives no
exemption from any of that.

**A respawned Rook can never castle.** The right dies with the original Rook.

## Sudden death — the snails

Any game that drags on long enough ends the same way. At **half-move 160**, two
snails arrive on **a5** and **h4**, each exactly four steps from the king it
hunts, and they crawl one square after every second half-move — White, Black,
*crawl*, White, Black, *crawl* — always straight at their target.

They are a third faction answering to nobody:

- **Nothing can capture a snail.** Not a piece, not a beam, not a blast. A
  Rook's beam breaks against the shell and stops there.
- **Nothing can block one, either.** Whatever is standing on the square it
  enters is eaten. The piece goes to its owner's graveyard, and nobody scores a
  Command Point for it. A body in the way buys you exactly one crawl.
- **The Fortress Zone does not stop them.** Domes block beams, blasts and
  chains; they do not block an immortal snail.
- **They never speed up.** A snail that sprints is not a snail. At one square
  per two half-moves they move at exactly the pace of a running king, so fleeing
  holds them off but never shakes them off — and the board has corners, and you
  still have an opponent to deal with.
- If a snail reaches the king it hunts, that side **loses immediately**.

Once the snails are out there are no draws. They settle it.

They exist because the game needed a clock. Over 24 simulated games the longest
ran 174 half-moves; without them, games cycled indefinitely on respawned
material.

## Scoreboard

For arcade scoring, count material destroyed with these values — not the chess
numbers, since this Bishop hits harder and this Queen has no combo.

| P | N | B | R | Q |
|---|---|---|---|---|
| 1 | 3 | 4 | 4 | 4 |

The panel tracks total kills, material destroyed, best single turn, and
friendly-fire incidents.

---

# Running it

### On the web

[Open the link](https://str0-0x.github.io/combo_chess/). Nothing to install, no
build step, no network calls once the page has loaded. Sound is synthesised with
the Web Audio API, so there are no audio files to download. It works on a phone,
where the panel stacks under the board and the fallen-piece tray becomes a
horizontal strip.

### On your own machine

The page fetches `engine.py`, `lessons.py` and `bridge.py` at startup, and
browsers forbid `fetch` over `file://`. So **double-clicking `index.html` will
not work** — you'll get a message telling you as much. Serve the folder over
HTTP instead:

```
python3 -m http.server 8000
```

Then open **http://localhost:8000**. Any static file server does the same job.
This is the price of the rules staying real `.py` files instead of being
transpiled or pasted into a string, and it costs nothing on Pages, which is
already HTTP.

Startup is about **200&nbsp;ms** on a desktop browser — the interpreter, the
three rule files and the first board.

### If you fork it

`index.html` is at the repository root, so GitHub Pages serves it with no
configuration — but the empty **`.nojekyll`** file at the root has to come with
it. Pages runs Jekyll by default, and Jekyll skips any folder called `vendor/`,
which here is the entire Python interpreter. Without that marker file the page
publishes and the thing that runs it silently doesn't.

The interpreter is vendored rather than loaded from a CDN, so the game has no
third-party runtime dependency and keeps working if a CDN doesn't.

---

# Tuning

Every rule is a live knob under **Settings**, applied immediately, including
mid-game: mines on or off, beam penetration, bishop ranges,
respawn prices, revivals per piece, and when the snails arrive. The defaults
came out of self-play analysis, not guesswork.

| Knob | Default |
|---|---|
| Pawn mines | on |
| Rook penetration | 1 |
| Bishop capture range | 1 |
| Bishop blast range | 3 |
| Respawn prices | P 2 · N 3 · B 3 · R 4 · Q 6 |
| Revivals per piece | 1 |
| Sudden death | half-move 160 |

Setting *Pawn mines* to 0 turns mines off and gives pawns the older
3-capture overrun chain instead.

## The opponent

Three difficulty levels. **Easy** plays at random, **Medium** takes the best
immediate material swing (counting collateral and friendly fire), and **Hard**
looks a reply ahead and subtracts what you'd win back. Hard also knows to run
from a snail, and will deliberately shoot its own pawn to punch a beam through.

---

# Under the hood

```
index.html      the page: the CSS shell and ui.js, joined
ui.js           the only JavaScript — canvas drawing, clicks, Web Audio
engine.py       the rules. the single source of truth
lessons.py      the eight tutorial boards
bridge.py       the JSON seam between Python and the page
vendor/         MicroPython compiled to WebAssembly (440 KB + loader)
tests/          16 suites, run on CPython against engine.py
cluster/        self-play on Kubernetes: simulator, Dockerfile, Job
analysis/       older balance scripts, written for earlier versions of the rules
```

The split is strict. `engine.py` holds every rule, every legal move, every blast
radius and the bot; `bridge.py` exposes it as JSON, one call per user action
rather than per frame; `ui.js` holds no rules at all — it asks Python which
squares to light up and draws what it is told. So the tests and the game you play
are checking and running the same code, and there is no second implementation to
drift out of step.

`engine.py` deliberately avoids what MicroPython lacks — no `copy`, no
`itertools`, no `dataclasses` — which is why it runs unchanged on both. Rebuild
the page after editing `ui.js` or the CSS:

```
cat shell_head.html ui.js shell_tail.html > index.html
```

Editing `index.html` directly works too; it is just those three joined.

Run the tests with:

```
for t in tests/*.py; do python3 "$t"; done
```

They cover piece abilities, the Fortress Zone from every direction, friendly
fire, check and mate, one-life respawns, mines (laying, blocking, pinning, and
what a blast does to them), castling in every legal and illegal case, and the
snails.

---

# Self-play on Kubernetes

[![Kubernetes self-play](https://github.com/STR0-0X/combo_chess/actions/workflows/selfplay.yml/badge.svg)](https://github.com/STR0-0X/combo_chess/actions/workflows/selfplay.yml)

Piece balance is measured, not guessed. The Hard bot plays itself on the live
rules, then on standard chess with the same seeds, and the report compares how
much of the killing each piece does.

The games run as a Kubernetes **Indexed Job**: 20 pods, four at a time, 25 seeds
each under both rulesets. That is 1,000 games.

- **No two pods play the same games.** Kubernetes numbers each pod, and the
  number picks its seeds.
- **A restarted pod cannot skew the numbers.** Every game is stored under its
  ruleset and seed, so a repeat is counted once.
- **Every run is reproducible.** The same seeds give the same games.
- **Results come back through the pod logs**, one line of JSON per game, so the
  cluster needs no shared storage.

This is how the Bishop's rule was settled. When he could not capture an adjacent
piece he made 9.7% of kills, against 16.6% in standard chess. Letting him capture
at any distance, with the blast still starting at three squares, brought him to
16.1%.

| Share of kills | Combo Chess | Standard chess |
|---|---|---|
| Pawn | 18.9% | 16.7% |
| Knight | 13.9% | 10.4% |
| Bishop | 16.1% | 16.6% |
| Rook | 26.6% | 23.2% |
| Queen | 18.8% | 25.7% |
| King | 5.6% | 7.3% |

500 games per ruleset. Margins of error are about one point or less.

To run it on your own machine with Docker and minikube:

```
minikube start --driver=docker --cpus=4 --memory=4096
docker build -t combo-selfplay:1 -f cluster/Dockerfile .
minikube image load combo-selfplay:1
kubectl apply -f cluster/job.yaml
kubectl wait --for=condition=complete job/combo-selfplay --timeout=60m
kubectl logs -l app=combo-selfplay --tail=-1 > results.jsonl
python3 cluster/selfplay.py report results.jsonl
```

Or skip the cluster: `python3 cluster/selfplay.py play --games 500 --workers 4 --out results.jsonl`

---

## License

[PolyForm Noncommercial 1.0.0](LICENSE) — free to play, study, modify and
share for any noncommercial purpose. Selling it, or putting it inside a paid
product or service, needs a separate licence.

This is a source-available licence, not an open-source one: it restricts
commercial use, which the OSI definition does not allow.
