// The browser's half of the co-op game. The game itself runs on the server (coop/ in the repo):
// this sends keys and mouse, and draws what comes back with the one-player game's own canvas and
// sound code. To hide the trip to the server and back, it moves your own survivor right away and
// lets the server's answer correct it, and it glides everything else from one update to the next.
import { TkCanvas } from "../tkcanvas.js?v=8bd58181e7";
import { GameAudio } from "../audio.js?v=d312895250";

const MANIFEST = new URL("../manifest.json?v=bee09c52e3", import.meta.url);
const $ = (id) => document.getElementById(id);
const el = $("game"), cover = $("cover"), stage = $("stage");
const options = new URLSearchParams(location.search);   // ?map=2, ?mute: silence, ?lag=80: pretend delay
const tk = new TkCanvas(el);
const audio = new GameAudio(options.has("mute"));
const LAG = Number(options.get("lag")) || 0;            // added to each round trip, in milliseconds

const STEP = 1000 / 60, TILE = 32, COLS = 32;
const GLIDE = 45;                       // ms to get from one update to the next (they come every 33)
const JUMP = 80;                        // px: anything that moves further than this at once just jumps
const OWN_SCREEN = 10_000_000;          // items from here on are the HUD: they don't glide
const SNAP = 60, SLACK = 3, PULL = 0.2; // how the server's position corrects the one shown here

let rotated = {}, baked = 0, version = "";
let socket = null, room = "", token = "", tries = 0, stopped = false, leaving = false;
let map = 0, mapNames = [], mapPictures = {};
let state = "", names = [], solid = new Set(), radius = 11;

// ---------------------------------------------------------------- the page around the game
function show(title, { text = "", setup = false, invite = false, act = "", upgrades = "", clear = false,
  keys = false, menu = !clear } = {}) {
  cover.hidden = false;
  cover.classList.toggle("see-through", clear);
  $("title").textContent = title;
  $("text").textContent = text;
  $("text").hidden = !text;
  $("upgrades").textContent = upgrades;
  $("upgrades").hidden = !upgrades;
  $("setup").hidden = !setup;
  $("invite").hidden = !invite;
  $("act").textContent = act;
  $("act").hidden = !act;
  $("keys").hidden = !keys;
  $("menu").hidden = !menu;
}

const store = {                         // some browsers block storage: then a reload can't rejoin
  get(k) { try { return sessionStorage.getItem("zd-coop-" + k) ?? ""; } catch { return ""; } },
  set(k, v) { try { sessionStorage.setItem("zd-coop-" + k, v); } catch { /* not kept */ } },
};
/** The random id the leaderboard knows this browser by; the one-player game makes the same one. */
function playerId() {
  let id = "";
  try { id = localStorage.getItem("zombie-defense/player") ?? ""; } catch { /* storage is blocked */ }
  if (!/^[0-9a-f]{32}$/.test(id)) {
    id = [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join("");
    try { localStorage.setItem("zombie-defense/player", id); } catch { /* new one next time */ }
  }
  return id;
}
let settings = {};
try { settings = JSON.parse(localStorage.getItem("zombie-defense/settings.json")) ?? {}; } catch { /* none */ }

const mapName = () => mapNames[map].toLowerCase().replace(/\b./g, (c) => c.toUpperCase());

/** The map, behind the page. */
function showMap(index) {
  map = index;
  for (const it of [...tk.items.values()]) tk.remove(it);
  tk.apply([1, 1, 0, 0]);               // a new picture; the game's own items replace it (see begin)
  Object.assign(tk.items.get(1), { img: mapPictures[map] + 1, c: [512, 384] });
}

function showRoom(r) {
  const mate = r.names[1 - you] ?? "your friend";
  names = r.names;
  if (r.map !== map) showMap(r.map);
  const upgrades = r.upgrades?.length ? "Upgrades: " + r.upgrades.join(", ").toLowerCase() : "";
  const was = state;
  state = r.state;
  if (state === "lobby") {
    $("link").value = `${location.origin}${location.pathname}?map=${map}#${room}`;
    show("Waiting for your friend", { invite: true, keys: true,
      text: `Send them this private link. ${mapName()} starts when they join.` });
  } else if (state === "play") {
    cover.hidden = true;
    if (was !== "play") el.focus();
  } else if (state === "paused") {
    show("Paused", { clear: true, act: "Go on", text: `${r.who} paused the game.`, upgrades, keys: true });
  } else if (state === "held") {
    show(`${mate} dropped out`, { clear: true, act: "Go on alone",
      text: `Holding their place for ${r.left} more seconds. They can still come back later.` });
  } else if (state === "over") {
    const f = r.final, time = `${Math.floor(f.time / 60)}:${String(f.time % 60).padStart(2, "0")}`;
    show(f.why, { clear: true, act: "Play again", upgrades, menu: true,
      text: `Level ${f.level} · ${f.xp} XP · ${f.kills} zombies · ${time}` });
  }
}

// ---------------------------------------------------------------- the connection
const later = (fn) => (LAG ? (...a) => setTimeout(fn, LAG / 2, ...a) : fn);
const send = later((text) => { if (socket?.readyState === 1) socket.send(text); });

function connect(ask) {
  const url = new URL("ws", location.href);
  url.protocol = url.protocol.replace("http", "ws");
  url.hash = url.search = "";
  const ws = socket = new WebSocket(url);
  ws.binaryType = "arraybuffer";
  ws.onopen = () => ws.send(JSON.stringify(ask));
  ws.onmessage = later((e) => { if (ws === socket) receive(e.data); });
  ws.onclose = () => { if (ws === socket && !stopped && !leaving) dropped(); };
}

function dropped() {
  state = "";
  if (!token || ++tries > 25) {
    show("Can't reach the co-op server", { act: "Try again",
      text: "It may be off or restarting. Your friend's link stops working if it restarted." });
    return;
  }
  show("Connection lost", { clear: true, text: "Getting you back in..." });
  setTimeout(() => connect({ room, token }), Math.min(4000, 500 * tries));
}

let you = 0;
function receive(data) {
  if (typeof data !== "string") { picture(data); return; }
  const m = JSON.parse(data);
  if (m.pong) { measured(m.pong, m.mate); return; }
  if (m.bye) {
    stopped = true;
    store.set("room", "");
    audio.tracks.forEach((t) => audio.musicStop(t.name));
    show(m.bye, { act: "New room" });
    return;
  }
  if (m.hello) {
    ({ room, token, you } = m.hello);
    tries = 0;
    store.set("room", room);
    store.set("token", token);
    history.replaceState(null, "", location.search + "#" + room);
    for (const id of tk.images.keys()) if (id > baked) tk.images.delete(id);
    if (version && m.hello.version !== version) {
      stopped = true;
      socket.close();
      show("The game is being updated", { text: "Reload the page in a minute.", act: "Reload" });
    }
    return;
  }
  if (m.forget) { m.forget.forEach((id) => tk.images.delete(id)); return; }
  if (m.start) begin(m.start);
  if (m.ops) tk.apply(m.ops);
  if (m.me) corrected(m.me);
  if (m.moves) moved(m.moves);
  if (m.shake && settings.shake !== false) shake = Math.min(10, shake + m.shake);
  for (const [what, name, value] of m.sounds ?? []) {
    if (what === "sfx") audio.sfx(name, value);
    else if (what === "play") audio.musicPlay(name, value);
    else if (what === "stop") audio.musicStop(name);
    else audio.musicVolume(name, value);
  }
  if (m.room) showRoom(m.room);
}

/** A picture the game made while playing: words, parts of the HUD. */
async function picture(data) {
  const v = new DataView(data), id = v.getUint32(0, true);
  const w = v.getUint16(4, true), h = v.getUint16(6, true), scale = v.getUint16(8, true);
  const bytes = new Blob([new Uint8Array(data, 10)]).stream().pipeThrough(new DecompressionStream("deflate"));
  tk.addPixels(id, w, h, new Uint8Array(await new Response(bytes).arrayBuffer()), scale);
}

// frames a second and ping, yours and your friend's, in the corner of the game
const trips = [], asked = new Map();
let pings = 0, drawn = 0, counted = performance.now(), fps = 0;
const ping = () => (trips.length ? Math.round(trips.reduce((a, b) => a + b) / trips.length) : 0);

function measured(n, mate) {
  if (!asked.has(n)) return;
  trips.push(performance.now() - asked.get(n));
  asked.delete(n);
  if (trips.length > 3) trips.shift();
  const lines = [[names[you], fps, ping()]];
  if (mate) lines.push([names[1 - you], ...mate]);
  const width = Math.max(...lines.map(([name]) => name.length));
  $("speed").replaceChildren(...lines.map(([name, frames, ms]) => {
    const line = document.createElement("div");
    const part = (text, slow, bad) => {
      const span = document.createElement("span");
      span.textContent = text;
      span.className = bad ? "bad" : slow ? "slow" : "";
      return span;
    };
    line.append(name.padEnd(width), part(String(frames).padStart(5) + " FPS", frames < 50, frames < 30),
      part(String(ms).padStart(5) + " ms", ms > 100, ms > 200));
    return line;
  }));
}
setInterval(() => {
  const now = performance.now();
  fps = Math.round(drawn * 1000 / (now - counted));
  drawn = 0;
  counted = now;
  if (socket?.readyState !== 1 || !token) return;
  asked.set(--pings, now);
  send(JSON.stringify([pings, fps, ping()]));
}, 1000);

// ---------------------------------------------------------------- your own survivor
const down = new Set();
let events = [], mouse = [512, 384];
let seq = 0, past = [], pos = null, told = [0, 0], speed = 0, sprite = "";
let mine = new Set();
const home = new Map();                 // your own items -> where the server last put them

/** The same as GameMap.resolve_circle in game/tilemap.py. */
function resolve(x, y) {
  const r = radius, at = (n) => Math.floor(n / TILE);
  for (let c = at(x - r), c1 = at(x + r); c <= c1; c++) {
    for (let w = at(y - r), w1 = at(y + r); w <= w1; w++) {
      if (c < 0 || c >= COLS || !solid.has(c + w * COLS)) continue;
      const nx = Math.max(c * TILE, Math.min(x, c * TILE + TILE));
      const ny = Math.max(w * TILE, Math.min(y, w * TILE + TILE));
      let dx = x - nx, dy = y - ny, d = Math.hypot(dx, dy);
      if (d >= r) continue;
      if (d < 1e-6) { dx = 0; dy = -1; d = 1; }
      x += dx / d * (r - d);
      y += dy / d * (r - d);
    }
  }
  return [Math.max(r, Math.min(1024 - r, x)), Math.max(r, Math.min(768 - r, y))];
}

function step() {
  if (socket?.readyState !== 1 || !pos) return;
  const held = (...keys) => keys.some((k) => down.has(k));
  const dx = held("d", "right") - held("a", "left"), dy = held("s", "down") - held("w", "up");
  if ((dx || dy) && speed && state === "play") {
    const far = speed / 60 / Math.hypot(dx, dy);
    pos = resolve(pos[0] + dx * far, pos[1] + dy * far);
  }
  send(JSON.stringify([++seq, ...mouse, ...events]));
  events = [];
  past.push([seq, ...pos]);
  if (past.length > 240) past.shift();
}

/** The server says where you were when it had heard step `n`. */
function corrected([n, x, y, fast, name]) {
  told = [x, y];
  speed = fast;
  sprite = name;
  while (past.length && past[0][0] < n) past.shift();
  const then = past[0]?.[0] === n ? past[0] : null;
  if (!pos || !fast || !then) { pos = [x, y]; past = []; return; }
  let ex = x - then[1], ey = y - then[2];
  const off = Math.hypot(ex, ey);
  if (off <= SLACK) return;
  if (off < SNAP) { ex *= PULL; ey *= PULL; }
  pos = [pos[0] + ex, pos[1] + ey];
  for (const p of past) { p[1] += ex; p[2] += ey; }
}

// ---------------------------------------------------------------- drawing
const gliding = new Map();
let shake = 0;

function begin(start) {
  for (const it of [...tk.items.values()]) tk.remove(it);
  gliding.clear();
  home.clear();
  past = [];
  pos = null;
  solid = new Set(start.solid);
  radius = start.radius;
  mine = new Set(start.mine);
  audio.tracks.forEach((t) => audio.musicStop(t.name));
}

function moved(a) {
  const now = performance.now();
  for (let i = 0; i < a.length;) {
    const id = a[i++], n = a[i++], to = a.slice(i, i += n), it = tk.items.get(id);
    if (!it) continue;
    if (mine.has(id)) { home.set(id, to); it.c = to; continue; }
    const from = it.c;
    if (id >= OWN_SCREEN || from.length !== n || Math.abs(to[0] - from[0]) > JUMP
        || Math.abs(to[1] - from[1]) > JUMP) {
      gliding.delete(id);
      it.c = to;
    } else gliding.set(id, { it, from: [...from], to, at: now });
  }
}

function draw(now, dt) {
  for (const [id, g] of gliding) {
    const k = Math.min(1, Math.max(0, now - g.at) / GLIDE);
    g.it.c = k === 1 ? g.to : g.to.map((v, i) => g.from[i] + (v - g.from[i]) * k);
    if (k === 1 || !tk.items.has(id)) gliding.delete(id);
  }
  if (pos) {
    const ox = pos[0] - told[0], oy = pos[1] - told[1];
    for (const [id, c] of home) {
      const it = tk.items.get(id);
      if (it) it.c = c[0] < -5 ? c : c.map((v, i) => v + (i % 2 ? oy : ox));
    }
    const pictures = rotated[sprite], body = tk.items.get([...mine][0]);
    if (pictures && body) {             // face the mouse right away too
      const turn = Math.atan2(mouse[1] - pos[1], mouse[0] - pos[0]) / (2 * Math.PI) * pictures.length;
      body.img = pictures[((Math.round(turn) % pictures.length) + pictures.length) % pictures.length] + 1;
    }
  }
  shake = Math.max(0, shake - 30 * dt);
  const wobble = () => Math.round((Math.random() * 2 - 1) * shake);
  tk.ctx.setTransform(1, 0, 0, 1, wobble(), wobble());
  tk.draw();
}

let last = 0, owed = 0;
function frame(now) {
  requestAnimationFrame(frame);
  if (now - last < 9.5) return;         // screens faster than 100 Hz: skip every other one
  const dt = Math.min(250, now - last);
  last = now;
  owed += dt;
  while (owed >= STEP) { step(); owed -= STEP; }
  draw(performance.now(), dt / 1000);
  drawn++;
}

// ---------------------------------------------------------------- keys and mouse (as in main.js)
const KEYS = { Enter: "return", Escape: "escape", " ": "space", ArrowUp: "up", ArrowDown: "down",
  ArrowLeft: "left", ArrowRight: "right", Delete: "delete", Backspace: "backspace", Tab: "tab" };
const keyName = (e) => (e.code === "NumpadEnter" ? "kp_enter" : KEYS[e.key] ?? e.key.toLowerCase());
const aim = (e) => {
  const r = el.getBoundingClientRect();
  mouse = [Math.round((e.clientX - r.left) * 1024 / r.width), Math.round((e.clientY - r.top) * 768 / r.height)];
};
function letGo() { down.clear(); events.push("~"); }

el.addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || /^F\d+$/.test(e.key)) return;
  e.preventDefault();
  down.add(keyName(e));
  events.push("+" + keyName(e));
});
el.addEventListener("keyup", (e) => { down.delete(keyName(e)); events.push("-" + keyName(e)); });
el.addEventListener("blur", letGo);
el.addEventListener("contextmenu", (e) => e.preventDefault());
el.addEventListener("pointermove", aim);
el.addEventListener("pointerdown", (e) => {
  e.preventDefault();
  el.focus();
  el.setPointerCapture(e.pointerId);
  aim(e);
  events.push("!" + (e.button + 1));
});
el.addEventListener("pointerup", (e) => { aim(e); events.push("?" + (e.button + 1)); });
document.addEventListener("visibilitychange", () => {   // a hidden tab stops sending: let go first
  if (document.hidden) { letGo(); send(JSON.stringify([++seq, ...mouse, ...events])); events = []; }
});
document.addEventListener("keydown", (e) => {           // Esc also ends a pause
  if (e.key === "Escape" && state === "paused" && document.activeElement !== el) $("act").click();
});
addEventListener("pagehide", () => { leaving = true; });

// ---------------------------------------------------------------- starting
$("setup").addEventListener("submit", (e) => {
  e.preventDefault();
  audio.unlock();
  const name = $("name").value;
  stopped = false;
  show("Connecting...");
  connect({ ...(room ? { room } : { new: 1, map }), name, player: playerId() });
});
$("copy").onclick = async () => {
  $("link").select();
  try { await navigator.clipboard.writeText($("link").value); } catch { document.execCommand("copy"); }
  $("copy").textContent = "Copied";
  setTimeout(() => { $("copy").textContent = "Copy link"; }, 1500);
};
$("act").onclick = () => {
  audio.unlock();
  if (stopped || !token) {
    if (!stopped) { location.reload(); return; }
    location.href = location.pathname + location.search;
  } else if (state === "over") send(JSON.stringify({ again: 1 }));
  else if (state === "paused" || state === "held") send(JSON.stringify({ go: 1 }));
  else { tries = 0; dropped(); }
  el.focus();
};

async function load() {
  const bytes = await (await fetch(MANIFEST)).arrayBuffer();
  if (crypto.subtle) {                  // missing on plain http, except on this computer itself
    const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    version = [...digest].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 10);
  }
  const m = JSON.parse(new TextDecoder().decode(bytes));
  rotated = m.rotated;
  baked = m.pictures.length;
  mapNames = m.map_names;
  mapPictures = m.maps;
  const sheets = await Promise.all(m.sheets.map(async (name) =>
    createImageBitmap(await (await fetch(new URL("../" + name, import.meta.url))).blob())));
  m.pictures.forEach(([s, x, y, w, h, scale], i) => tk.addSheetImage(i + 1, sheets[s], x, y, w, h, scale));
  for (const [k, file] of Object.entries(m.audio.files)) m.audio.files[k] = "../" + file;
  audio.load(m.audio);
}

const touchOnly = matchMedia("(pointer: coarse)").matches && !matchMedia("(any-pointer: fine)").matches;
if (touchOnly) {
  show("This game needs a keyboard and mouse", { text: "Open this link on a computer to play." });
} else {
  load().then(() => {
    window.zdCoop = { tk, audio, trips, get state() { return state; }, get pos() { return pos; },
      get told() { return told; } };
    const chosen = Number(options.get("map"));
    showMap(mapNames[chosen] ? chosen : 0);
    requestAnimationFrame(frame);
    room = location.hash.slice(1);
    $("name").value = settings.name ?? "";
    if (room && room === store.get("room")) {   // a reload: straight back in
      token = store.get("token");
      show("Getting you back in...");
      connect({ room, token });
      return;
    }
    $("go").textContent = room ? "Join the game" : "Start a room";
    show(room ? `You're invited to ${mapName()}` : `${mapName()} co-op`, { setup: true, keys: true,
      text: "Hold the camp together. You share your coins, your level and four lives." });
    $("name").focus();
  }).catch((e) => show("The game didn't load", { text: String(e), act: "Reload" }));
}
