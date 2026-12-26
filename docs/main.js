// Loads Python (Pyodide) and the game, feeds it keys and mouse, and runs the frame loop.
import { TkCanvas } from "./tkcanvas.js?v=8bd58181e7";
import { GameAudio } from "./audio.js?v=d312895250";

// Python (Pyodide) is served from this site's own pyodide/ folder, put there by build.py
const PYODIDE = new URL("pyodide/", import.meta.url).href;
const $ = (id) => document.getElementById(id);
const el = $("game"), status = $("status"), perf = $("perf"), cover = $("cover"), play = $("play");
const tk = new TkCanvas(el);
// for testing: ?mute plays in silence, ?perf shows how long each frame takes
const options = new URLSearchParams(location.search);
const audio = new GameAudio(options.has("mute"));
const SAVES = "zombie-defense/";        // where scores and options live in localStorage
const t0 = performance.now();
const marks = {};
const mark = (name) => { marks[name] = Math.round(performance.now() - t0); };

function fail(text) {
  status.textContent = "The game hit an error.";
  $("error").textContent = text;
  play.hidden = true;
  cover.hidden = false;
}

// ---------------------------------------------------------------- what Python calls
const bridge = {
  flush(ops) {
    const buf = ops.getBuffer("f64");
    try { tk.apply(buf.data); } finally { buf.release(); }
  },
  image(id, w, h, data, scale) {
    const buf = data.getBuffer("u8");
    try { tk.addPixels(id, w, h, buf.data, scale); } finally { buf.release(); }
  },
  error: fail,
  sfx: (name, volume) => audio.sfx(name, volume),
  musicPlay: (name, loop) => audio.musicPlay(name, loop),
  musicStop: (name) => audio.musicStop(name),
  musicVolume: (name, level) => audio.musicVolume(name, level),
  // some browsers block storage (private windows): then scores just last until the page closes
  load(name) { try { return localStorage.getItem(SAVES + name) ?? ""; } catch { return ""; } },
  save(name, text) { try { localStorage.setItem(SAVES + name, text); } catch { /* not kept */ } },
  // the shared scores: request() gives a ticket, answer() is "" until its reply is in, then the
  // reply's JSON, or "null" if it failed. keepalive: a score still goes out if the tab is closed
  request(what, body) {
    const ticket = ++tickets;
    fetch("api/" + what, { signal: AbortSignal.timeout(5000), keepalive: true, cache: "no-store",
      ...(body && { method: "POST", body, headers: { "Content-Type": "application/json" } }) })
      .then((r) => (r.ok ? r.json() : null)).catch(() => null)
      .then((data) => answers.set(ticket, JSON.stringify(data)));
    return ticket;
  },
  goTo(page) { location.href = page; },
  answer(ticket) {
    const text = answers.get(ticket) ?? "";
    if (text) answers.delete(ticket);
    return text;
  },
};
const answers = new Map();
let tickets = 0;

// ---------------------------------------------------------------- keys and mouse
const KEYS = { Enter: "Return", Escape: "Escape", " ": "space", ArrowUp: "Up", ArrowDown: "Down",
  ArrowLeft: "Left", ArrowRight: "Right", Delete: "Delete", Backspace: "BackSpace", Tab: "Tab" };

function listen(event) {
  const send = event.callKwargs ? (...a) => event(...a) : event;
  const keysym = (e) => (e.code === "NumpadEnter" ? "KP_Enter" : KEYS[e.key] ?? e.key);
  const at = (e) => {
    const r = el.getBoundingClientRect();
    return [Math.round((e.clientX - r.left) * 1024 / r.width),
      Math.round((e.clientY - r.top) * 768 / r.height)];
  };
  el.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || /^F\d+$/.test(e.key)) return;
    e.preventDefault();
    send("<KeyPress>", keysym(e));
  });
  el.addEventListener("keyup", (e) => send("<KeyRelease>", keysym(e)));
  el.addEventListener("blur", () => send("<FocusOut>"));
  el.addEventListener("contextmenu", (e) => e.preventDefault());
  el.addEventListener("pointermove", (e) => send("<Motion>", "", ...at(e)));
  el.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    el.focus();
    el.setPointerCapture(e.pointerId);
    send("<ButtonPress>", "", ...at(e), e.button + 1);
  });
  el.addEventListener("pointerup", (e) => send("<ButtonRelease>", "", ...at(e), e.button + 1));
  el.addEventListener("wheel", (e) => {
    e.preventDefault();
    send("<MouseWheel>", "", 0, 0, 0, -e.deltaY);
  }, { passive: false });
}

// ---------------------------------------------------------------- the frame loop
function loop(pump, stats) {
  let last = 0, shownAt = 0, frames = 0, py = 0, paint = 0;
  perf.hidden = !options.has("perf");
  const frame = (now) => {
    requestAnimationFrame(frame);
    if (now - last < 12) return;        // screens faster than 60-80 Hz: skip the extras
    last = now;
    py += pump();
    const a = performance.now();
    tk.draw();
    paint += performance.now() - a;
    frames++;
    if (now - shownAt >= 1000) {
      const [scene, zombies, kills] = stats().split("|");
      window.zdPerf = { fps: Math.round(frames * 1000 / (now - shownAt)), python: py / frames,
        paint: paint / frames, scene, zombies: +zombies, kills: +kills, items: tk.items.size };
      const p = window.zdPerf;
      perf.textContent = `${p.fps} fps | python ${p.python.toFixed(1)} ms | paint `
        + `${p.paint.toFixed(1)} ms | ${p.zombies} zombies`;
      shownAt = now; frames = 0; py = 0; paint = 0;
    }
  };
  requestAnimationFrame(frame);
}

// ---------------------------------------------------------------- loading
async function loadSheets() {
  const text = await (await fetch("manifest.json?v=bee09c52e3")).text();
  const m = JSON.parse(text);
  const sheets = await Promise.all(m.sheets.map(async (name) =>
    createImageBitmap(await (await fetch(name)).blob())));
  m.pictures.forEach(([s, x, y, w, h, scale], i) =>
    tk.addSheetImage(i + 1, sheets[s], x, y, w, h, scale));
  mark("pictures");
  audio.load(m.audio);
  return text;
}

async function boot() {
  const manifest = loadSheets();
  const zip = fetch("game.zip?v=a54b4bfcb5").then((r) => r.arrayBuffer());
  status.textContent = "Loading Python (about 12 MB the first time)...";
  const { loadPyodide } = await import(PYODIDE + "pyodide.mjs");
  const py = await loadPyodide({ indexURL: PYODIDE });
  mark("python");
  status.textContent = "Starting the game...";
  py.FS.mkdirTree("/game");
  py.unpackArchive(await zip, "zip", { extractDir: "/game" });
  py.runPython("import sys; sys.path.insert(0, '/game')");
  const web = py.pyimport("web_main"), tkweb = py.pyimport("tkweb");
  mark("imports");
  web.start(bridge, await manifest);
  mark("ready");
  tk.draw();
  window.zd = { py, web, tkweb, tk, audio, marks };
  listen(tkweb.event);
  status.textContent = "Ready.";
  play.hidden = false;
  play.focus();
  play.onclick = () => {
    cover.hidden = true;
    audio.unlock();
    el.focus();
    loop(tkweb.pump, web.stats);
  };
}

// Phones and tablets have no keyboard and mouse: say so instead of downloading the game,
// with a button for anyone who wants to try anyway (a tablet with a keyboard, say).
const start = () => boot().catch((e) => fail(String(e.stack || e)));
const touchOnly = matchMedia("(pointer: coarse)").matches && !matchMedia("(any-pointer: fine)").matches;
if (touchOnly) {
  status.textContent = "";
  $("computer").hidden = false;
  $("anyway").onclick = () => { $("computer").hidden = true; start(); };
} else {
  start();
}
