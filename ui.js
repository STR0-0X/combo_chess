/* ===================================================================
   Combo Chess - the presentation layer.

   Python owns the game. This file owns the pixels and the sound, and
   talks to engine.py through bridge.py. It holds no rules of its own:
   every legal move, every highlight and every blast radius in here was
   computed in Python.
   =================================================================== */

const FILES = "abcdefgh";
const GLYPH = {
  wK: "♔", wQ: "♕", wR: "♖", wB: "♗", wN: "♘", wP: "♙",
  bK: "♚", bQ: "♛", bR: "♜", bB: "♝", bN: "♞", bP: "♟",
};
const NAME = { K: "King", Q: "Queen", R: "Rook", B: "Bishop", N: "Knight", P: "Pawn" };

const LIGHT = "#e8ded0", DARK = "#a98f78";
const SEL = "#f2d16b", MOVE = "#4fa86a", CAP = "#d1453f";
const SPLASH = "#e08a3c", FF = "#b5449b";
const ZONE = "#5b7fb5", ZONE_EDGE = "#8fb6e8";
const MINE = "#4fd1e8";   // mines belong to nobody: one look for all of them
const STUN = "#7e57c2", SNAIL_C = "#c9a227", REVIVED = "#e8d24a";

const PAD = 26;
let SQ = 64;
let BOT_STEP_MS = 620;

const idx = (r, c) => r * 8 + c;
const unidx = (k) => [Math.floor(k / 8), k % 8];
const sqName = (k) => FILES[k % 8] + (8 - Math.floor(k / 8));
const isSnail = (p) => p != null && p[0] === "s";
const livesUsed = (p) => (p == null ? 0 : p.length - 2);

/* ---------------- Python ---------------- */

const Py = {
  mp: null,
  async boot(onProgress) {
    onProgress("loading Python…");
    const { loadMicroPython } = await import("./vendor/micropython.mjs");
    this.mp = await loadMicroPython({
      url: "./vendor/micropython.wasm",
      stdout: (s) => console.log("[py]", s),
    });
    onProgress("loading the rules…");
    for (const f of ["engine.py", "lessons.py", "bridge.py"]) {
      const res = await fetch("./" + f);
      if (!res.ok) throw new Error("could not fetch " + f);
      this.mp.FS.writeFile(f, await res.text());
    }
    this.mp.runPython("import bridge");
  },
  call(expr) {
    this.mp.runPython("_r = " + expr);
    return JSON.parse(this.mp.globals.get("_r"));
  },
  str(s) { return JSON.stringify(s); },
};

/* ---------------- sound ---------------- */

const Sound = {
  on: true, ctx: null,
  ensure() {
    if (!this.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      try { this.ctx = new AC(); } catch (e) { return null; }
    }
    if (this.ctx.state === "suspended") this.ctx.resume().catch(() => {});
    return this.ctx;
  },
  semi(base, n) { return base * Math.pow(2, n / 12); },
  notesFor(ev, kills, step) {
    switch (ev) {
      case "move":    return [[165, 55, 0.30, "sine", 0]];
      case "spawn":   return [[392, 55, 0.40, "triangle", 10], [588, 90, 0.45, "triangle", 0]];
      case "check":   return [[880, 80, 0.50, "square", 45], [880, 110, 0.50, "square", 0]];
      case "promote": return [[523, 60, 0.45, "triangle", 8], [659, 60, 0.45, "triangle", 8],
                              [784, 140, 0.50, "triangle", 0]];
      case "ff":      return [[104, 150, 0.55, "sawtooth", 20], [87, 200, 0.50, "sawtooth", 0]];
      case "end":     return [[330, 130, 0.45, "sine", 10], [262, 130, 0.45, "sine", 10],
                              [175, 340, 0.50, "sine", 0]];
      case "mine":    return [[150, 70, 0.50, "square", 18], [112, 150, 0.45, "sawtooth", 0]];
      default: {
        // a kill: one ascending note per body, raised three semitones per combo link
        const base = this.semi(262, 3 * step), n = Math.max(1, kills), out = [];
        for (let i = 0; i < n; i++)
          out.push([this.semi(base, 4 * i), i === 0 ? 85 : 65,
                    i === 0 ? 0.55 : 0.48, "square", i < n - 1 ? 12 : 0]);
        return out;
      }
    }
  },
  play(ev, kills = 1, step = 0) {
    if (!this.on) return;
    const ctx = this.ensure();
    if (!ctx) return;
    let t = ctx.currentTime + 0.01;
    for (const [freq, ms, gain, wave, gap] of this.notesFor(ev, kills, step)) {
      const dur = ms / 1000, osc = ctx.createOscillator(), g = ctx.createGain();
      osc.type = wave;
      osc.frequency.setValueAtTime(freq, t);
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(gain * 0.5, t + Math.min(0.006, dur / 3));
      g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      osc.connect(g).connect(ctx.destination);
      osc.start(t); osc.stop(t + dur + 0.02);
      t += dur + gap / 1000;
    }
  },
};

/* ---------------- app ---------------- */

const App = {
  V: null,                 // the view Python last handed us
  sel: null,
  hl: { quiets: [], caps: [], collateral: {}, mineBlast: {} },
  hover: null,
  flash: new Map(),
  flashTimer: null,
  drag: null,
  bots: { w: "off", b: "off" },
  thinking: false,
  showZones: true,
  timers: [],

  clearTimers() { this.timers.forEach(clearTimeout); this.timers = []; },
  later(fn, ms) {
    const t = setTimeout(() => { this.timers = this.timers.filter(x => x !== t); fn(); }, ms);
    this.timers.push(t); return t;
  },

  show(html) {
    this.clearTimers();
    this.thinking = false;
    document.getElementById("app").innerHTML = html;
  },

  /* ---- screens ---- */

  showMenu() {
    this.V = null;
    this.show(`<div class="screen">
      <h1>COMBO CHESS</h1>
      <p class="sub">every capture is an explosion, nothing stays dead</p>
      <button class="mb primary" data-go="newgame">New Game</button>
      <button class="mb" data-go="tutorial">Tutorial</button>
      <button class="mb" data-go="settings">Settings</button>
      <button class="mb" data-go="rules">Rules</button>
      <p class="sub" style="margin-top:28px">the rules run on Python, in your browser</p>
    </div>`);
  },

  showNewGame() {
    this.show(`<div class="screen">
      <h1>New Game</h1><p class="sub">who is playing?</p>
      <button class="mb primary" data-go="vscpu">Versus CPU</button>
      <button class="mb" data-start="off,off">Two Players</button>
      <button class="mb" data-start="careful,careful">Watch CPU vs CPU</button>
      <button class="mb" data-go="menu">Back</button></div>`);
  },

  showVsCpu() {
    this.show(`<div class="screen">
      <h1>Versus CPU</h1><p class="sub">pick your side and the difficulty</p>
      <div class="opts">
        <div class="row"><span>You play</span>
          <label><input type="radio" name="side" value="w" checked> White</label>
          <label><input type="radio" name="side" value="b"> Black</label></div>
        <div class="row"><span>Difficulty</span>
          <label><input type="radio" name="lvl" value="random"> Easy</label>
          <label><input type="radio" name="lvl" value="greedy"> Medium</label>
          <label><input type="radio" name="lvl" value="careful" checked> Hard</label></div>
      </div>
      <button class="mb primary" id="startVs">Start</button>
      <button class="mb" data-go="newgame">Back</button></div>`);
    document.getElementById("startVs").onclick = () => {
      const side = document.querySelector("input[name=side]:checked").value;
      const lvl = document.querySelector("input[name=lvl]:checked").value;
      side === "w" ? this.startGame("off", lvl) : this.startGame(lvl, "off");
    };
  },

  showTutorialMenu() {
    const names = Py.call("bridge.api_lessons()");
    this.show(`<div class="screen">
      <h1>Tutorial</h1><p class="sub">eight short lessons, in order</p>
      <div class="lessongrid">${names.map((n, i) =>
        `<button class="mb" data-lesson="${i}">${i + 1}.&nbsp; ${n}</button>`).join("")}</div>
      <button class="mb" data-go="menu">Back</button></div>`);
  },

  showSettings() {
    const cfg = Py.call("bridge.api_get_cfg()");
    const knob = (label, key, lo, hi, sub, note) => `
      <div class="knob"><label>${label}</label>
      <input type="number" min="${lo}" max="${hi}"
        value="${sub ? cfg.cost[sub] : cfg[key]}" data-key="${key}" data-sub="${sub || ""}">
      ${note ? `<small>${note}</small>` : ""}</div>`;
    this.show(`<div class="screen wide">
      <h1>Settings</h1><p class="sub">changes apply immediately, including mid-game</p>
      <div class="cols">
        <div class="card"><h3>Pieces</h3>
          ${knob("Pawn mines", "pawn_mines", 0, 1, null,
                 "1 = on. 0 turns mines off and restores the 3-capture chain")}
          ${knob("Pawn max captures", "pawn_chain", 1, 6, null, "only used when mines are off")}
          ${knob("Rook penetration", "rook_penetration", 0, 7, null,
                 "bodies the beam kills behind its target")}
          ${knob("Rook beam range", "rook_beam_range", 0, 8, null,
                 "0 = unlimited; empty squares are always free")}
          ${knob("Bishop capture range", "bishop_min_range", 1, 7, null,
                 "1 = captures at any distance; higher = cannot capture closer than this")}
          ${knob("Bishop blast range", "bishop_blast_range", 1, 7, null,
                 "he only detonates from this range out")}
        </div>
        <div class="card"><h3>Economy</h3>
          ${knob("Respawns per turn", "respawns_per_turn", 0, 4)}
          ${knob("Revivals per piece", "revivals", 0, 3, null,
                 "1 = a piece may come back once, then it is gone")}
          ${knob("Respawn surcharge", "respawn_surcharge", 0, 4, null,
                 "each respawn raises the price of the next")}
          <h3>Snails</h3>
          ${knob("Sudden death at half-move", "sudden_death_ply", 0, 300, null,
                 "snails arrive to end a long game; 0 = never")}
          ${knob("Half-moves per crawl", "snail_period", 1, 12, null,
                 "2 = after every second half-move")}
          ${knob("Crawls per speed-up", "snail_accel", 0, 20, null,
                 "0 = steady, which is what a snail should be")}
          <h3>Respawn prices</h3>
          ${["P", "N", "B", "R", "Q"].map(k => knob(NAME[k], "cost", 0, 20, k)).join("")}
        </div>
      </div>
      <div class="toggles">
        <label><input type="checkbox" id="sndTog" ${Sound.on ? "checked" : ""}> sound</label>
        <label><input type="checkbox" id="zoneTog" ${this.showZones ? "checked" : ""}> show Fortress Zones</label>
      </div>
      <button class="mb" data-go="menu">Back</button></div>`);
    for (const el of document.querySelectorAll(".knob input")) {
      el.oninput = () => {
        const v = parseInt(el.value, 10);
        if (Number.isNaN(v)) return;
        Py.call(`bridge.api_set_cfg(${Py.str(el.dataset.key)}, ${v}, ${Py.str(el.dataset.sub)})`);
      };
    }
    document.getElementById("sndTog").onchange = e => {
      Sound.on = e.target.checked; if (Sound.on) Sound.play("spawn");
    };
    document.getElementById("zoneTog").onchange = e => { this.showZones = e.target.checked; };
  },

  rulesBody() {
    return `<div class="rules">
      <p><b>Every piece moves exactly as it does in chess.</b> What changes is what
      happens when a piece kills. Checkmate the enemy king or capture him to win — or lose on the spot if a snail
      reaches yours.</p>
      <h3>Pawn &mdash; Minelayer</h3><p>A pawn that captures leaves a <b>mine</b> on
      the square it came from, automatically, every time.
      <b>Mines belong to nobody</b> &mdash; they all look alike, and every one is as
      dangerous to the side that laid it. Promotion ends the turn.</p>
      <ul class="rl">
        <li><b>A mine stops a slider dead.</b> A rook, bishop or queen whose path
          crosses a mine halts on top of it and cannot go on, and nothing checks
          through a mine either.</li>
        <li><b>It pins whatever lands on it</b> for one turn. But the pin belongs to
          that <i>piece</i>, not the square: kill the pinned piece and the pin dies
          with it, so whatever takes its place arrives free.</li>
        <li><b>Explosions set mines off; beams don't.</b> A mine caught in a Bishop's
          blast goes up with it and the square is cleared. A Rook's beam flies
          straight over and leaves it there. A detonated mine harms nothing.</li>
        <li><b>Knights jump clean over.</b> A pawn may step onto a mine but cannot
          double-step past one, and nobody castles across one.</li>
        <li><b>A dome nullifies mines outright.</b> None is ever laid inside a
          Fortress Zone, and a king <b>clears every mine his dome covers</b> the
          moment he walks up to it &mdash; harmlessly, pinning nobody. So a mine and
          a dome never share a square, and kings are never pinned.</li>
      </ul>
      <h3>Knight &mdash; Tactical Vault</h3><p>After a capture, either make a second
      L-jump capture <i>or</i> a non-capturing jump to escape. Either ends the turn; you
      may decline both.</p>
      <h3>Bishop &mdash; Mortar</h3><p>Moves and captures as normal. From <b>three
      squares or more</b> it lands on the victim and destroys the three diagonal tiles ahead of the
      landing square — friend or foe.</p>
      <h3>Rook &mdash; Piercing Beam</h3><p>Lands on the victim's square; the beam
      continues through <b>one more body</b> behind it. Empty squares cost it nothing.
      Halts at the board edge or a Fortress Zone perimeter.</p>
      <h3>Queen &mdash; Battery</h3><p>No combo, no beam, no blast. Her kills bank
      <b>2 Command Points</b>.</p>
      <h3>King &mdash; Fortress Zone</h3><p>Projects a 3&times;3 aura. <b>Nothing may
      enter it from outside</b> — beams stop at the perimeter, blast tiles inside are
      spared, combo chains cannot step across. This applies to both zones and whoever
      fired, so your own beam is stopped by your own king's pocket. An ordinary capture still walks in. That
      includes capturing the king himself.</p>
      <h3>Friendly fire</h3><p>A body is a body. The Rook and Bishop may
      <b>deliberately target their own piece</b> to punch a beam through — never their
      own King. Killing your own earns no CP. <b>A King only ever dies to an ordinary
      capture</b> — never a beam, a blast or a combo.</p>
      <h3>Command Points</h3><p>+1 per kill, +2 for the Queen's.
      Spend them to put a dead piece back on any empty square in your own first two
      ranks. It is a <b>free action</b> — you still move. On the turn it arrives, a
      respawned piece may not move into a Fortress Zone. Put it on a mine and it is pinned
      until your next turn. Pawn 2, Knight 3, Bishop 3,
      Rook 4, Queen 6. <b>Each piece can only come back once.</b></p>
      <h3>Check</h3><p>A warning that your king can be captured next turn. You do not
      have to answer it, and a king left in check can be taken. <b>Checkmate</b> ends the
      game at once: every move gets the king captured, and no respawn saves him.
      Castling and en passant work as in chess. If you have no move, or
      every one is mined shut, you forfeit the turn.</p>
      <h3>Draw</h3><p>Neither side has the pieces to take the other king: bare kings, or a
      single Knight or Bishop, with no respawn anyone can afford. It is also a
      draw if the snails eat both kings on the same crawl.</p>
      <h3>Sudden death &mdash; the snails</h3><p>At half-move <b>160</b> two snails
      arrive on a5 and h4, each four steps from the king it hunts, and crawl one square
      after <b>every second half-move</b>. Nothing captures them, nothing blocks them,
      the dome does not stop them, and <b>they never speed up</b>. Whatever stands on
      the square a snail enters is eaten — no CP for anyone. A body in the way buys
      exactly one crawl.</p>
      </div>`;
  },

  showRules() {
    this.show(`<div class="screen wide"><h1>Rules</h1>${this.rulesBody()}
      <button class="mb" data-go="menu">Back</button></div>`);
  },

  /* The same rules, over a game in progress. Going out to the menu would
     throw the game away, so this is an overlay: the board stays live
     underneath and nothing is lost. */
  showRulesOverlay() {
    if (document.getElementById("rulesOver")) return;
    const el = document.createElement("div");
    el.id = "rulesOver";
    el.className = "overlay";
    el.innerHTML = `<div class="overlaybox"><h1>Rules</h1>${this.rulesBody()}
      <button class="mb" id="closeRules">Back to the game</button></div>`;
    document.body.appendChild(el);
    const close = () => {
      el.remove();
      document.removeEventListener("keydown", this.escClose);
    };
    el.querySelector("#closeRules").onclick = close;
    el.onclick = (e) => { if (e.target === el) close(); };
    this.escClose = (e) => { if (e.key === "Escape") close(); };
    document.addEventListener("keydown", this.escClose);
  },

  /* ---- the game screen ---- */

  startGame(whiteBot, blackBot, lesson = -1) {
    this.bots = { w: whiteBot, b: blackBot };
    this.sel = null;
    this.hl = { quiets: [], caps: [], collateral: {}, mineBlast: {} };
    this.drag = null;
    this.flash = new Map();
    this.thinking = false;
    this.saidOver = false; this.saidSnails = false; this.lastStatus = null;
    this.buildGame(lesson >= 0);
    this.V = Py.call(`bridge.api_new_game(${lesson})`);
    this.draw();
    this.maybeBot();
  },

  buildGame(inLesson) {
    this.show(`<div class="gamewrap">
      <div class="boardwrap"><canvas id="board"></canvas>
        <div id="msg" class="msg"><div class="mt"></div><div class="ms"></div>
          <div class="mdismiss"></div></div>
        <div id="feed" class="feed"></div>
      </div>
      <div class="panel">
        <div id="turnLbl" class="turn"></div>
        <div id="cpLbl" class="dim"></div>
        <pre id="scoreLbl" class="score"></pre>
        <div id="hint" class="hint"></div>
        <div class="btns">
          <button id="endTurnBtn" disabled>End turn</button>
          <button id="undoBtn">Undo</button>
          <button id="newBtn">New game</button>
          <button id="rulesBtn">Rules</button>
          <button data-go="menu">Menu</button>
        </div>
        ${inLesson ? `<div id="lessonBox" class="lessonbox"></div>
          <div class="lessonnav">
            <button id="prevLesson">\u2039 Previous</button>
            <button id="nextLesson">Next \u203a</button>
          </div>` : `
        <div class="botbox"><b>Bot</b>
          <div class="row"><span>White</span><select id="botW"></select></div>
          <div class="row"><span>Black</span><select id="botB"></select></div>
        </div>
        <p class="dim small">Drag a fallen piece from the tray onto your first two
          ranks to bring it back.</p>
        <b class="loghdr">Log</b><pre id="logBox" class="log"></pre>`}
      </div></div>`);

    const cv = document.getElementById("board");
    this.canvas = cv;
    this.ctx = cv.getContext("2d");
    this.resize();
    cv.addEventListener("pointerdown", e => this.onDown(e));
    cv.addEventListener("pointermove", e => this.onMove(e));
    cv.addEventListener("pointerup", e => this.onUp(e));
    cv.addEventListener("pointerleave", () => { this.hover = null; this.draw(); });

    document.getElementById("endTurnBtn").onclick = () => this.forceEnd();
    document.getElementById("undoBtn").onclick = () => this.undo();
    document.getElementById("newBtn").onclick = () => this.newGame();
    document.getElementById("rulesBtn").onclick = () => this.showRulesOverlay();

    if (inLesson) {
      document.getElementById("nextLesson").onclick = () => this.nextLesson();
      document.getElementById("prevLesson").onclick = () => this.prevLesson();
    } else {
      for (const [id, col] of [["botW", "w"], ["botB", "b"]]) {
        const sel = document.getElementById(id);
        sel.innerHTML = ["off", "random", "greedy", "careful"]
          .map(l => `<option ${this.bots[col] === l ? "selected" : ""}>${l}</option>`).join("");
        sel.onchange = () => { this.bots[col] = sel.value; this.maybeBot(); };
      }
    }
  },

  resize() {
    const cv = this.canvas;
    if (!cv) return;
    this.trayBelow = window.innerWidth < 820;
    let w, h;
    if (this.trayBelow) {
      const avail = window.innerWidth - 22;
      SQ = Math.max(30, Math.min(68, Math.floor((avail - PAD * 2) / 8)));
      this.TRAY_W = SQ * 8; this.TRAY_X = PAD;
      this.TRAY_Y = PAD + SQ * 8 + PAD + 8;
      this.SLOT_H = Math.max(28, Math.round(SQ * 0.72));
      w = PAD * 2 + SQ * 8; h = this.TRAY_Y + this.SLOT_H * 2 + 10;
    } else {
      const avail = Math.min(window.innerWidth - 380, window.innerHeight - 40);
      SQ = Math.max(36, Math.min(68, Math.floor((avail - PAD * 2) / 8)));
      this.TRAY_W = Math.round(SQ * 1.7);
      this.TRAY_X = PAD + SQ * 8 + PAD * 0.4;
      this.TRAY_Y = PAD; this.SLOT_H = Math.round(SQ * 0.7);
      w = PAD * 2 + SQ * 8 + this.TRAY_W; h = PAD * 2 + SQ * 8;
    }
    const dpr = window.devicePixelRatio || 1;
    cv.width = w * dpr; cv.height = h * dpr;
    cv.style.width = w + "px"; cv.style.height = h + "px";
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  },

  cell(r, c) { return [PAD + c * SQ, PAD + r * SQ]; },
  xyToSq(x, y) {
    const c = Math.floor((x - PAD) / SQ), r = Math.floor((y - PAD) / SQ);
    return (r >= 0 && r < 8 && c >= 0 && c < 8) ? idx(r, c) : null;
  },

  traySlots(color) {
    if (!this.V) return [];
    const out = [], top = color === "b", H = this.SLOT_H;
    this.V.tray[color].slice(0, 5).forEach((s, i) => {
      let x, y, w;
      if (this.trayBelow) {
        w = Math.floor(this.TRAY_W / 5) - 5;
        x = this.TRAY_X + i * (w + 5);
        y = this.TRAY_Y + (top ? 0 : H);
      } else {
        w = this.TRAY_W - 14; x = this.TRAY_X;
        y = top ? this.TRAY_Y + i * H : this.TRAY_Y + SQ * 8 - H - i * H;
      }
      out.push({ ...s, x, y, w, h: H - 5 });
    });
    return out;
  },

  slotAt(x, y) {
    for (const color of ["w", "b"])
      for (const s of this.traySlots(color))
        if (x >= s.x && x <= s.x + s.w && y >= s.y && y <= s.y + s.h)
          return { color, kind: s.k, enabled: s.enabled };
    return null;
  },

  /* ---- drawing ---- */

  allSplash() {
    const out = new Set();
    for (const list of Object.values(this.hl.collateral || {}))
      for (const k of list) out.add(k);
    return out;
  },

  // mines a blast would set off: shown apart from the body count, because
  // clearing one costs nothing and kills nobody
  allMineBlast() {
    const out = new Set();
    for (const list of Object.values(this.hl.mineBlast || {}))
      for (const k of list) out.add(k);
    return out;
  },
  hoverSplash() {
    if (this.hover == null) return new Set();
    const l = (this.hl.collateral || {})[String(this.hover)];
    return new Set(l || []);
  },

  draw() {
    const V = this.V;
    if (!V || !this.canvas) return;
    const x2 = this.ctx;
    x2.fillStyle = "#1f1c1a";
    x2.fillRect(0, 0, this.canvas.width, this.canvas.height);

    const wz = this.showZones ? new Set(V.zones.w) : new Set();
    const bz = this.showZones ? new Set(V.zones.b) : new Set();
    const every = this.allSplash(), focused = this.hoverSplash();
    const mineBlast = this.allMineBlast();
    const mineFocus = this.hover == null ? new Set()
      : new Set((this.hl.mineBlast || {})[String(this.hover)] || []);
    const quiets = new Set(this.hl.quiets), caps = new Set(this.hl.caps);
    const mines = new Map(V.mines), stunned = new Set(V.stunned);

    for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) {
      const k = idx(r, c), [x, y] = this.cell(r, c);
      x2.fillStyle = (r + c) % 2 === 0 ? LIGHT : DARK;
      x2.fillRect(x, y, SQ, SQ);

      if (wz.has(k) || bz.has(k)) {
        x2.save(); x2.globalAlpha = 0.15; x2.fillStyle = ZONE;
        x2.fillRect(x, y, SQ, SQ); x2.restore();
      }
      if ((V.status === "check") && V.board[r][c] === V.turn + "K") {
        x2.strokeStyle = CAP; x2.lineWidth = 5;
        x2.strokeRect(x + 2.5, y + 2.5, SQ - 5, SQ - 5);
      }
      if (this.sel === k) {
        x2.strokeStyle = SEL; x2.lineWidth = 4;
        x2.strokeRect(x + 2, y + 2, SQ - 4, SQ - 4);
      }
      if (every.has(k)) {
        const solid = focused.has(k), tgt = V.board[r][c];
        const friendly = tgt != null && tgt[0] === V.turn;
        x2.strokeStyle = friendly ? FF : SPLASH;
        x2.lineWidth = solid ? 5 : 3;
        x2.setLineDash(solid ? [] : [5, 4]);
        x2.strokeRect(x + 3, y + 3, SQ - 6, SQ - 6);
        x2.setLineDash([]);
        if (friendly) this.drawX(x, y, FF);
      }

      const p = V.board[r][c];
      if (p && isSnail(p)) this.drawSnail(x, y, p[1]);
      else if (p) {
        x2.font = `${Math.round(SQ * 0.68)}px "DejaVu Sans","Segoe UI Symbol","Arial Unicode MS",serif`;
        x2.textAlign = "center"; x2.textBaseline = "middle";
        x2.fillStyle = p[0] === "w" ? "#ffffff" : "#171412";
        x2.fillText(GLYPH[p.slice(0, 2)], x + SQ / 2, y + SQ / 2 + 2);
        if (livesUsed(p)) {
          x2.beginPath(); x2.arc(x + SQ - 10, y + 10, 5, 0, Math.PI * 2);
          x2.fillStyle = REVIVED; x2.fill();
        }
      }

      // A mine sits alone on its square - whatever lands on one sets it off -
      // so it is drawn centred, as the obstacle it now is. It goes down before
      // the move markers, never over them.
      if (mines.has(k)) {
        this.drawMine(x, y);
        if (mineBlast.has(k)) {        // the blast would set this one off
          x2.strokeStyle = MINE; x2.lineWidth = mineFocus.has(k) ? 5 : 3;
          x2.setLineDash(mineFocus.has(k) ? [] : [5, 4]);
          x2.strokeRect(x + 3, y + 3, SQ - 6, SQ - 6);
          x2.setLineDash([]);
        }
      }

      if (quiets.has(k)) {
        if (mines.has(k)) {
          // legal to land here, and mined: ring it instead of hiding the mine
          x2.beginPath(); x2.arc(x + SQ / 2, y + SQ / 2, SQ * 0.36, 0, Math.PI * 2);
          x2.strokeStyle = MOVE; x2.lineWidth = 3; x2.stroke();
        } else {
          x2.beginPath(); x2.arc(x + SQ / 2, y + SQ / 2, SQ * 0.14, 0, Math.PI * 2);
          x2.fillStyle = MOVE; x2.fill();
        }
      }
      if (caps.has(k)) {
        const tgt = V.board[r][c], own = tgt != null && tgt[0] === V.turn;
        x2.strokeStyle = own ? FF : CAP; x2.lineWidth = 5;
        x2.strokeRect(x + 2.5, y + 2.5, SQ - 5, SQ - 5);
        if (own) this.drawX(x, y, FF);
      }
    }

    for (const zone of [wz, bz]) for (const k of zone) {
      const [r, c] = unidx(k), [x, y] = this.cell(r, c);
      x2.strokeStyle = ZONE_EDGE; x2.lineWidth = 4; x2.beginPath();
      if (r === 0 || !zone.has(idx(r - 1, c))) { x2.moveTo(x, y); x2.lineTo(x + SQ, y); }
      if (r === 7 || !zone.has(idx(r + 1, c))) { x2.moveTo(x, y + SQ); x2.lineTo(x + SQ, y + SQ); }
      if (c === 0 || !zone.has(idx(r, c - 1))) { x2.moveTo(x, y); x2.lineTo(x, y + SQ); }
      if (c === 7 || !zone.has(idx(r, c + 1))) { x2.moveTo(x + SQ, y); x2.lineTo(x + SQ, y + SQ); }
      x2.stroke();
    }

    for (const k of stunned) {
      const [r, c] = unidx(k), [x, y] = this.cell(r, c);
      x2.strokeStyle = STUN; x2.lineWidth = 4; x2.setLineDash([2, 3]);
      x2.strokeRect(x + 3, y + 3, SQ - 6, SQ - 6); x2.setLineDash([]);
      x2.font = `bold ${Math.round(SQ * 0.22)}px sans-serif`;
      x2.fillStyle = STUN; x2.textAlign = "center"; x2.textBaseline = "middle";
      x2.fillText("⦸", x + SQ * 0.2, y + SQ * 0.2);
    }

    x2.font = `${Math.round(SQ * 0.18)}px sans-serif`;
    x2.fillStyle = "#9c938a"; x2.textAlign = "center"; x2.textBaseline = "middle";
    for (let c = 0; c < 8; c++) {
      const [x] = this.cell(0, c);
      x2.fillText(FILES[c], x + SQ / 2, PAD / 2);
      x2.fillText(FILES[c], x + SQ / 2, PAD + SQ * 8 + PAD / 2);
    }
    for (let r = 0; r < 8; r++) {
      const [, y] = this.cell(r, 0);
      x2.fillText(String(8 - r), PAD / 2, y + SQ / 2);
    }

    this.drawTray();

    for (const [k, col] of this.flash) {
      const [r, c] = unidx(k), [x, y] = this.cell(r, c);
      x2.strokeStyle = col; x2.lineWidth = 6;
      x2.strokeRect(x + 1, y + 1, SQ - 2, SQ - 2);
    }
    if (this.drag) {
      x2.font = `${Math.round(SQ * 0.68)}px "DejaVu Sans","Segoe UI Symbol",serif`;
      x2.textAlign = "center"; x2.textBaseline = "middle";
      x2.fillStyle = this.drag.color === "w" ? "#ffffff" : "#171412";
      x2.fillText(GLYPH[this.drag.color + this.drag.kind[0]], this.drag.x, this.drag.y);
    }
    this.updatePanel();
    const prev = this.lastStatus;
    this.lastStatus = V.status;
    this.announceState(prev);
  },

  drawMine(x, y) {
    const x2 = this.ctx, cx = x + SQ / 2, cy = y + SQ / 2, rad = SQ * 0.15;
    x2.save();
    x2.shadowColor = MINE; x2.shadowBlur = SQ * 0.22;
    for (let a = 0; a < 180; a += 45) {
      const dx = rad * 1.75 * Math.cos(a * Math.PI / 180);
      const dy = rad * 1.75 * Math.sin(a * Math.PI / 180);
      x2.beginPath(); x2.moveTo(cx - dx, cy - dy); x2.lineTo(cx + dx, cy + dy);
      x2.strokeStyle = MINE; x2.lineWidth = Math.max(2, SQ * 0.045);
      x2.lineCap = "round"; x2.stroke();
    }
    x2.restore();
    x2.beginPath(); x2.arc(cx, cy, rad, 0, Math.PI * 2);
    x2.fillStyle = "#15343b"; x2.fill();
    x2.strokeStyle = MINE; x2.lineWidth = Math.max(2, SQ * 0.05); x2.stroke();
    x2.beginPath(); x2.arc(cx - rad * 0.28, cy - rad * 0.28, rad * 0.26, 0, Math.PI * 2);
    x2.fillStyle = MINE; x2.fill();
  },

  drawX(x, y, col) {
    const x2 = this.ctx, m = SQ * 0.22;
    x2.strokeStyle = col; x2.lineWidth = 4; x2.beginPath();
    x2.moveTo(x + m, y + m); x2.lineTo(x + SQ - m, y + SQ - m);
    x2.moveTo(x + SQ - m, y + m); x2.lineTo(x + m, y + SQ - m);
    x2.stroke();
  },

  drawSnail(x, y, hunts) {
    const x2 = this.ctx, body = hunts === "w" ? "#8d6b3f" : "#5c4a2e";
    x2.beginPath();
    x2.ellipse(x + SQ / 2, y + SQ - SQ * 0.26, SQ * 0.37, SQ * 0.14, 0, 0, Math.PI * 2);
    x2.fillStyle = body; x2.fill();
    x2.strokeStyle = "#2b2118"; x2.lineWidth = 2; x2.stroke();
    x2.beginPath(); x2.arc(x + SQ - SQ * 0.25, y + SQ * 0.3, SQ * 0.08, 0, Math.PI * 2);
    x2.fillStyle = "#2b2118"; x2.fill();
    x2.beginPath(); x2.arc(x + SQ / 2 - SQ * 0.02, y + SQ / 2, SQ * 0.3, 0, Math.PI * 2);
    x2.fillStyle = SNAIL_C; x2.fill();
    x2.strokeStyle = "#2b2118"; x2.lineWidth = 2; x2.stroke();
    x2.beginPath(); x2.arc(x + SQ / 2 - SQ * 0.02, y + SQ / 2, SQ * 0.19, 0, Math.PI * 1.7);
    x2.strokeStyle = "#2b2118"; x2.lineWidth = 3; x2.stroke();
    const tx = x + SQ - SQ * 0.19, ty = y + SQ - SQ * 0.17;
    x2.beginPath(); x2.arc(tx, ty, SQ * 0.15, 0, Math.PI * 2);
    x2.fillStyle = "#2b2118"; x2.fill();
    x2.font = `bold ${Math.round(SQ * 0.2)}px sans-serif`;
    x2.fillStyle = "#f2ece4"; x2.textAlign = "center"; x2.textBaseline = "middle";
    x2.fillText(hunts === "w" ? "W" : "B", tx, ty + 1);
  },

  drawTray() {
    const x2 = this.ctx;
    x2.font = `bold ${Math.round(SQ * 0.15)}px sans-serif`;
    x2.fillStyle = "#9c938a"; x2.textBaseline = "middle";
    x2.textAlign = this.trayBelow ? "left" : "center";
    x2.fillText(this.trayBelow ? "FALLEN — drag onto your first two ranks" : "FALLEN",
      this.trayBelow ? this.TRAY_X : this.TRAY_X + (this.TRAY_W - 14) / 2, this.TRAY_Y - 9);
    for (const color of ["w", "b"]) for (const s of this.traySlots(color)) {
      const held = this.drag && this.drag.kind === s.k && this.drag.color === color;
      x2.fillStyle = s.enabled ? "#302c28" : "#262321";
      x2.fillRect(s.x, s.y, s.w, s.h);
      x2.strokeStyle = s.enabled ? SEL : "#3a3532";
      x2.lineWidth = s.enabled ? 2 : 1;
      x2.strokeRect(s.x + 0.5, s.y + 0.5, s.w - 1, s.h - 1);
      if (!held) {
        x2.font = `${Math.round(this.trayBelow ? s.h * 0.78 : SQ * 0.42)}px "DejaVu Sans","Segoe UI Symbol",serif`;
        x2.textAlign = "center"; x2.textBaseline = "middle";
        x2.fillStyle = s.enabled ? (color === "w" ? "#fff" : "#171412")
                                 : (color === "w" ? "#6b6560" : "#4a4441");
        x2.fillText(GLYPH[color + s.k[0]], s.x + s.h * 0.52, s.y + s.h / 2);
      }
      x2.textBaseline = "middle";
      if (this.trayBelow) {
        x2.font = `${Math.max(10, Math.round(s.h * 0.36))}px sans-serif`;
        x2.textAlign = "left"; x2.fillStyle = s.enabled ? "#f2ece4" : "#5f5954";
        x2.fillText("x" + s.n, s.x + s.h * 0.95, s.y + s.h / 2);
        x2.textAlign = "right"; x2.fillStyle = s.enabled ? SEL : "#5f5954";
        x2.fillText(String(s.cost), s.x + s.w - 6, s.y + s.h / 2);
      } else {
        x2.font = `${Math.round(SQ * 0.17)}px sans-serif`;
        x2.textAlign = "left"; x2.fillStyle = s.enabled ? "#f2ece4" : "#5f5954";
        x2.fillText("x" + s.n, s.x + s.h * 1.05, s.y + s.h * 0.34);
        x2.fillStyle = s.enabled ? SEL : "#5f5954";
        x2.fillText(s.cost + " CP", s.x + s.h * 1.05, s.y + s.h * 0.68);
      }
    }
  },

  updatePanel() {
    const V = this.V, el = id => document.getElementById(id);
    if (!el("turnLbl")) return;
    let txt;
    if (V.draw && !V.winner) txt = "Draw - " + V.draw;
    else if (V.winner) txt = (V.winner === "w" ? "White" : "Black") + " wins";
    else {
      txt = (V.turn === "w" ? "White" : "Black") + " to move";
      if (V.status === "check") txt += "  ·  CHECK";
      if (V.snailsOut) txt += "  ·  " + (V.snailsDueIn ? `snails crawl in ${V.snailsDueIn}` : "SNAILS CRAWL");
      else if (V.snailsEnabled && V.snailsDueIn <= 20) txt += `  ·  sudden death in ${V.snailsDueIn}`;
    }
    el("turnLbl").textContent = txt;
    el("cpLbl").textContent = `White ${V.cp.w} CP     Black ${V.cp.b} CP`;
    const w = V.score.w, b = V.score.b, p = (n, l) => String(n).padStart(l);
    el("scoreLbl").textContent =
      "        kills value best  FF\n" +
      `White  ${p(w.kills,5)}${p(w.value,6)}${p(w.best,5)}${p(w.ff,4)}\n` +
      `Black  ${p(b.kills,5)}${p(b.value,6)}${p(b.best,5)}${p(b.ff,4)}`;

    const hint = el("hint");
    if (hint) {
      let msg;
      if (V.lesson != null)
        msg = V.lessonDone
          ? "The board is yours now — both colours, every legal move. Try the " +
            "piece out, break it, see what it can't do. Previous and Next " +
            "step through the lessons; New game resets this board."
          : "";
      else if (V.winner || V.draw) msg = "Game over. New game to play again.";
      else if (this.thinking) msg = "Bot is thinking…";
      else if (V.chain && V.chain.mode === "pawn")
        msg = `Overrun: ${V.chain.kills} kill(s). Take another or end the turn.`;
      else if (V.chain && V.chain.mode === "knight")
        msg = "Tactical Vault: take a second target (red) or jump to safety (green).";
      else msg = "Green = move, red = capture, orange = collateral, purple X = your " +
        "own piece dies. Rook and Bishop may fire into their own piece to punch " +
        "through. Hover to isolate one shot. Mines belong to nobody: a slider " +
        "stops dead on one instead of passing, and whatever lands on a mine is " +
        "pinned for a turn.";
      hint.textContent = msg;
    }
    if (el("endTurnBtn")) el("endTurnBtn").disabled = !V.chain;
    if (el("logBox")) { el("logBox").textContent = V.log.join("\n"); el("logBox").scrollTop = 1e6; }
    if (el("lessonBox")) {
      const L = el("lessonBox");
      if (V.lessonDone) {
        L.className = "lessonbox done";
        L.textContent = `${V.lesson + 1}. ${V.lessonName}  -  done\n\n`
          + `${V.lessonDoneText}\n\nPlay on as long as you like: you control `
          + `both sides now.`;
      } else {
        L.className = "lessonbox";
        L.textContent = `${V.lesson + 1}. ${V.lessonName}\n\n${V.lessonText}`;
      }
      el("nextLesson").textContent =
        V.lesson + 1 < V.lessonCount ? "Next \u203a" : "Menu";
      el("prevLesson").disabled = V.lesson === 0;
    }
  },

  /* ---- interaction ---- */

  evXY(e) {
    const r = this.canvas.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top];
  },

  onMove(e) {
    const [x, y] = this.evXY(e);
    if (this.drag) { this.drag.x = x; this.drag.y = y; this.draw(); return; }
    const sq = this.xyToSq(x, y);
    if (sq !== this.hover) { this.hover = sq; this.draw(); }
  },

  onUp(e) {
    if (!this.drag) return;
    const kind = this.drag.kind; this.drag = null;
    const sq = this.xyToSq(...this.evXY(e));
    if (sq != null && this.V.respawnSquares.includes(sq)) {
      this.V = Py.call(`bridge.api_respawn(${Py.str(kind)}, ${sq})`);
      Sound.play("spawn");
      this.flashSquares([sq], MOVE);
    }
    this.hl = { quiets: [], caps: [], collateral: {}, mineBlast: {} };
    this.draw();
  },

  onDown(e) {
    const V = this.V;
    if (!V || this.thinking) return;
    Sound.ensure();
    const [x, y] = this.evXY(e);
    if (V.winner || V.draw) return;

    const hit = this.slotAt(x, y);
    if (hit) {
      if (hit.enabled) {
        this.drag = { kind: hit.kind, color: hit.color, x, y };
        this.sel = null;
        this.hl = { quiets: V.respawnSquares, caps: [], collateral: {} };
        this.draw();
      }
      return;
    }

    const sq = this.xyToSq(x, y);
    if (sq == null) return;

    if (this.sel != null &&
        (this.hl.quiets.includes(sq) || this.hl.caps.includes(sq))) {
      this.playMove(this.sel, sq);
      return;
    }

    if (this.bots[V.turn] !== "off") return;
    this.sel = sq;
    this.hl = Py.call(`bridge.api_moves_for(${sq})`);
    if (!this.hl.quiets.length && !this.hl.caps.length) {
      // Mid-combo, a click on anything else must not look like the chain was
      // lost: keep the chaining piece selected and its options on screen.
      if (V.chain) {
        this.sel = V.chain.sq;
        this.hl = Py.call(`bridge.api_moves_for(${V.chain.sq})`);
      } else this.sel = null;
    }
    this.draw();
  },

  playMove(src, dst) {
    const mover = this.V.turn;
    this.V = Py.call(`bridge.api_move(${src}, ${dst})`);
    const ev = this.V.event || { deaths: [], step: 0 };
    this.announce(ev, mover);
    if (this.V.chain) {
      this.sel = this.V.chain.sq;
      this.hl = Py.call(`bridge.api_moves_for(${this.V.chain.sq})`);
    } else {
      this.sel = null;
      this.hl = { quiets: [], caps: [], collateral: {}, mineBlast: {} };
    }
    this.draw();
    if (!this.V.chain) this.later(() => this.tickThenBot(), 320);
  },

  announce(ev, mover) {
    const deaths = ev.deaths || [];
    const own = deaths.filter(d => d.own);
    if (own.length) Sound.play("ff", deaths.length, ev.step);
    else if (ev.promoted) Sound.play("promote");
    else if (deaths.length) Sound.play("kill", deaths.length, ev.step);
    else if (ev.mined) Sound.play("mine");
    else Sound.play("move");
    if (this.V.status === "check" && !(this.V.winner || this.V.draw))
      this.later(() => Sound.play("check"), 200);
    if (this.V.winner || this.V.draw) this.later(() => Sound.play("end"), 260);
    this.flashSquares(deaths.map(d => d.sq), own.length ? FF : CAP);
    for (const d of deaths) this.feedKill(ev.killer || (mover + "?"), d.piece);
  },

  /* The kill feed: one line per body, newest at the bottom, top-right of the
     board. Each line holds for a few seconds and then fades out. */
  feedKill(killer, victim) {
    const feed = document.getElementById("feed");
    if (!feed || !victim) return;
    const NAMES = { K: "King", Q: "Queen", R: "Rook", B: "Bishop", N: "Knight", P: "Pawn" };
    const tag = (p) => {
      const s = document.createElement("span");
      if (p[0] === "s") { s.className = "kn snail"; s.textContent = "Snail"; return s; }
      s.className = "kn " + p[0];
      s.textContent = (p[0] === "w" ? "White " : "Black ") + (NAMES[p[1]] || "");
      return s;
    };
    const row = document.createElement("div");
    const own = killer[0] === victim[0];
    row.className = "kf" + (own ? " ff" : "");
    const verb = document.createElement("span");
    verb.className = "kv"; verb.textContent = "killed";
    row.append(tag(killer), verb, tag(victim));
    feed.style.left = (PAD + SQ * 8 - 6) + "px";
    feed.style.top = (PAD + 6) + "px";
    feed.appendChild(row);
    while (feed.children.length > 6) feed.removeChild(feed.firstChild);
    setTimeout(() => row.classList.add("out"), 3200);
    setTimeout(() => row.remove(), 4200);
  },

  /* The big moments get said out loud, over the board. Transient notices fade
     by themselves; the end of a game stays until it is clicked away. */
  say(title, sub, kind, ms, actions) {
    const box = document.getElementById("msg");
    if (!box) return;
    if (this.msgTimer) { clearTimeout(this.msgTimer); this.msgTimer = null; }
    box.querySelector(".mt").textContent = title;
    box.querySelector(".ms").textContent = sub || "";
    box.querySelector(".ms").style.display = sub ? "" : "none";
    const sticky = !ms;
    const foot = box.querySelector(".mdismiss");
    box.onclick = null;
    if (actions && actions.length) {
      // a dead end needs a way out, not a dismissal
      foot.textContent = "";
      foot.className = "mdismiss mbtns";
      for (const a of actions) {
        const btn = document.createElement("button");
        btn.textContent = a.label;
        btn.onclick = (e) => { e.stopPropagation(); this.hideSay(); a.go(); };
        foot.appendChild(btn);
      }
    } else {
      foot.className = "mdismiss";
      foot.textContent = sticky ? "click to dismiss" : "";
      if (sticky) box.onclick = () => this.hideSay();
    }
    // centre it on the BOARD, not the canvas - the canvas also holds the tray
    box.style.left = (PAD + SQ * 4) + "px";
    box.style.top = (PAD + SQ * 4) + "px";
    box.className = "msg show " + (kind || "");
    this.msgSticky = sticky;
    if (!sticky) this.msgTimer = this.later(() => this.hideSay(), ms);
  },

  hideSay() {
    const box = document.getElementById("msg");
    if (!box) return;
    box.className = "msg";
    box.onclick = null;
    this.msgSticky = false;
    if (this.msgTimer) { clearTimeout(this.msgTimer); this.msgTimer = null; }
  },

  /* Called after every view change: decides what, if anything, to announce. */
  announceState(prev) {
    const V = this.V;
    if (!V) return;
    if (V.winner || V.draw) {
      if (this.saidOver) return;
      this.saidOver = true;
      const snail = (V.log[V.log.length - 1] || "").indexOf("SNAIL") >= 0;
      const title = V.winner ? (V.winner === "w" ? "WHITE WINS" : "BLACK WINS")
                             : "DRAW";
      const sub = V.winner
        ? (snail ? "A snail reached the king. Nothing could have stopped it."
                 : (V.log[V.log.length - 1] || "").indexOf("CHECKMATE") >= 0
                   ? "Checkmate." : "The king was captured.")
        : V.draw.charAt(0).toUpperCase() + V.draw.slice(1);
      // in a lesson the board is now frozen, so offer the exits
      this.say(title, sub, "over", 0,
               V.lesson == null ? null : this.lessonExits(V));
      return;
    }
    // sudden death: announce the arrival once
    if (V.snailsOut && !this.saidSnails) {
      this.saidSnails = true;
      this.say("SUDDEN DEATH", "Two snails are on the board and crawling at the " +
               "kings. Nothing captures them and nothing blocks them.", "snail", 2600);
      return;
    }
    if (V.status === "pinned" && prev !== "pinned") {
      this.say("MINED SHUT", (V.turn === "w" ? "White" : "Black") +
               " has no move that isn't pinned, and forfeits the turn.", "check", 2100);
      return;
    }
    if (V.status === "check" && prev !== "check")
      this.say("CHECK", (V.turn === "w" ? "White" : "Black") + "'s king can be captured.",
               "check", 1500);
  },

  flashSquares(sqs, col) {
    if (!sqs.length) return;
    for (const k of sqs) this.flash.set(k, col);
    if (this.flashTimer) clearTimeout(this.flashTimer);
    this.flashTimer = setTimeout(() => { this.flash = new Map(); this.draw(); }, 300);
  },

  forceEnd() {
    if (!this.V.chain) return;
    this.V = Py.call("bridge.api_end_turn()");
    this.sel = null; this.hl = { quiets: [], caps: [], collateral: {}, mineBlast: {} };
    this.draw();
    this.later(() => this.tickThenBot(), 320);
  },

  undo() {
    this.clearTimers(); this.thinking = false;
    this.hideSay();
    this.saidOver = false; this.saidSnails = false; this.lastStatus = null;
    this.V = Py.call(`bridge.api_undo(${Py.str(this.bots.w)}, ${Py.str(this.bots.b)})`);
    this.sel = null; this.hl = { quiets: [], caps: [], collateral: {}, mineBlast: {} };
    this.drag = null;
    this.draw();
  },

  newGame() {
    if (this.V.lesson != null) {
      this.hideSay();
      this.saidOver = false; this.saidSnails = false; this.lastStatus = null;
      this.V = Py.call(`bridge.api_new_game(${this.V.lesson})`);
      this.sel = null; this.hl = { quiets: [], caps: [], collateral: {}, mineBlast: {} };
      this.draw();
    } else this.startGame(this.bots.w, this.bots.b);
  },

  lessonExits(V) {
    const out = [{ label: "Restart", go: () => this.startGame("off", "off", V.lesson) }];
    if (V.lesson > 0)
      out.push({ label: "Previous", go: () => this.startGame("off", "off", V.lesson - 1) });
    if (V.lesson + 1 < V.lessonCount)
      out.push({ label: "Next lesson", go: () => this.startGame("off", "off", V.lesson + 1) });
    else
      out.push({ label: "Menu", go: () => this.showMenu() });
    return out;
  },

  prevLesson() {
    if (this.V.lesson > 0) this.startGame("off", "off", this.V.lesson - 1);
  },

  nextLesson() {
    const n = this.V.lesson;
    if (n + 1 < this.V.lessonCount) this.startGame("off", "off", n + 1);
    else this.showMenu();
  },

  /* ---- snails + bot ---- */

  tickThenBot() { this.tickSnails(); this.maybeBot(); },

  tickSnails() {
    const V = this.V;
    if (!V || V.winner || V.draw) return;
    if (!V.snailsOut) {
      if (V.snailsEnabled && V.snailsDueIn === 0) { Sound.play("check"); this.draw(); }
      return;
    }
    const r = Py.call("bridge.api_tick_snails()");
    if (!r.crawled) return;
    this.V = r.view;
    if (r.eaten.length) {
      Sound.play("ff", r.eaten.length, 0);
      this.flashSquares(r.eaten.map(e => e.sq), SNAIL_C);
      for (const e of r.eaten) this.feedKill("s", e.piece);
    } else Sound.play("move");
    this.draw();
  },

  maybeBot() {
    const V = this.V;
    if (!V || this.thinking || V.winner || V.draw) return;
    if (this.bots[V.turn] === "off") return;
    this.thinking = true;
    this.updatePanel();
    this.later(() => this.botPlay(), 350);
  },

  botPlay() {
    const V = this.V;
    this.thinking = false;
    if (!V || V.winner || V.draw) return;
    const level = this.bots[V.turn];
    if (level === "off") return;
    const pick = Py.call(`bridge.api_bot_choose(${Py.str(level)})`);
    if (pick == null) return;
    if (pick.respawned) { this.V = Py.call("bridge.api_view()"); Sound.play("spawn"); this.draw(); }
    if (pick.endTurn) {
      this.V = Py.call("bridge.api_end_turn()");
      this.draw();
      this.later(() => this.tickThenBot(), 250);
      return;
    }
    this.playMoveAsBot(pick.src, pick.dst);
  },

  playMoveAsBot(src, dst) {
    const mover = this.V.turn;
    this.V = Py.call(`bridge.api_move(${src}, ${dst})`);
    this.announce(this.V.event || { deaths: [], step: 0 }, mover);
    if (this.V.chain) {
      this.sel = this.V.chain.sq;
      this.hl = Py.call(`bridge.api_moves_for(${this.V.chain.sq})`);
      this.draw();
      this.thinking = true;
      this.later(() => { this.thinking = false; this.botPlay(); }, BOT_STEP_MS);
    } else {
      this.sel = null; this.hl = { quiets: [], caps: [], collateral: {}, mineBlast: {} };
      this.draw();
      this.later(() => this.tickThenBot(), 250);
    }
  },
};

/* A handle for the browser console: inspect state, poke the engine.
   window.CC.py("bridge.api_view()") runs Python from devtools. */
window.CC = {
  App, Sound,
  get SQ() { return SQ; },
  get view() { return App.V; },
  py: (expr) => Py.call(expr),
  exec: (src) => Py.mp.runPython(src),
};

/* ---------------- boot ---------------- */

document.addEventListener("click", (e) => {
  const go = e.target.closest("[data-go]");
  if (go) return ({
    menu: () => App.showMenu(), newgame: () => App.showNewGame(),
    vscpu: () => App.showVsCpu(), settings: () => App.showSettings(),
    tutorial: () => App.showTutorialMenu(), rules: () => App.showRules(),
  })[go.dataset.go]();
  const st = e.target.closest("[data-start]");
  if (st) { const [w, b] = st.dataset.start.split(","); return App.startGame(w, b); }
  const ls = e.target.closest("[data-lesson]");
  if (ls) App.startGame("off", "off", parseInt(ls.dataset.lesson, 10));
});

window.addEventListener("resize", () => {
  if (App.canvas && App.V) { App.resize(); App.draw(); }
});

(async () => {
  const app = document.getElementById("app");
  const say = (m) => {
    app.innerHTML = `<div class="screen"><h1>COMBO CHESS</h1>
      <p class="sub">${m}</p></div>`;
  };
  say("starting…");
  try {
    await Py.boot(say);
    App.showMenu();
  } catch (err) {
    const local = location.protocol === "file:";
    app.innerHTML = `<div class="screen"><h1>COMBO CHESS</h1>
      <p class="sub">${local
        ? "Opened straight from disk, so the browser blocked loading the Python files."
        : "Could not start: " + String(err.message || err)}</p>
      ${local ? `<div class="rules" style="max-width:520px">
        <p>The rules live in real <code>.py</code> files that the page fetches at
        startup, and <code>file://</code> forbids that. Serve the folder over HTTP
        instead — from the project folder, run:</p>
        <pre class="log" style="height:auto">python3 -m http.server 8000</pre>
        <p>then open <b>http://localhost:8000</b>. On GitHub Pages it just works.</p>
      </div>` : ""}</div>`;
    console.error(err);
  }
})();
