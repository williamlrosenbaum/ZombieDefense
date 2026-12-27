// The keyboard, for both pages: the one-player game and co-op.
//
// The game remembers which keys are held, so a key press or release that it never hears about would
// leave the survivor standing still or running off. That is what most of this guards against.

const NAMES = { Enter: "return", Escape: "escape", " ": "space", ArrowUp: "up", ArrowDown: "down",
  ArrowLeft: "left", ArrowRight: "right", Delete: "delete", Backspace: "backspace", Tab: "tab" };
const MOVES = new Set(["w", "a", "s", "d", "up", "left", "down", "right"]);
const nameOf = (e) => (e.code === "NumpadEnter" ? "kp_enter" : NAMES[e.key] ?? e.key.toLowerCase());

/** `playing()` says if the game is on. Then it gets the keys wherever the focus is; otherwise only
 *  while the canvas has it. `press`, `release` and `letGo` (of everything) are told what happens. */
export function listenKeys(canvas, { playing, press, release, letGo }) {
  const held = new Map();               // physical key -> the name it was pressed under
  const up = (code) => {
    if (!held.has(code)) return;
    release(held.get(code));
    held.delete(code);
  };
  const dropAll = () => { held.clear(); letGo(); };

  addEventListener("keydown", (e) => {
    if (!playing() && e.target !== canvas) return;
    const name = nameOf(e);
    if (e.metaKey || /^f\d+$/.test(name)) return;
    // Ctrl and Alt sit right next to WASD: still walk, and don't open a bookmark or save window
    if ((e.ctrlKey || e.altKey) && !MOVES.has(name)) return;
    e.preventDefault();
    if (!e.repeat) up(e.code);          // its release got lost
    if (!held.has(e.code)) held.set(e.code, name);
    press(held.get(e.code));
  });
  // by physical key: with Shift, Alt or another layout the same key can go up under another name
  addEventListener("keyup", (e) => {
    if (e.key === "Meta") dropAll();    // a Mac doesn't report keys that go up while Cmd is down
    else up(e.code);
  });
  addEventListener("blur", dropAll);
  document.addEventListener("visibilitychange", () => { if (document.hidden) dropAll(); });

  // a click or right-click next to the game must not take the keyboard away from it
  addEventListener("mousedown", (e) => {
    if (!playing() || e.target === canvas || e.target.closest?.("a")) return;
    e.preventDefault();
    canvas.focus();
  });
  addEventListener("contextmenu", (e) => {
    if (e.target === canvas || playing()) e.preventDefault();
  });
}
