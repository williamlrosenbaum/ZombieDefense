"""The App: window, fixed-timestep game loop and the scene stack."""
import sys
import time
import traceback
import tkinter as tk
from tkinter import messagebox

from .. import config as C
from .audio import AudioEngine
from .input import Input
from .save import Settings, SaveManager, HighScores
from . import screenshot


def _windows_setup():
    """Crisp pixels on scaled displays and a 1 ms timer for smooth frame pacing."""
    if sys.platform != "win32":
        return
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.winmm.timeBeginPeriod(1)
    except (AttributeError, OSError):
        pass


class App:
    MAX_STEPS = 5

    def __init__(self):
        _windows_setup()
        self.root = tk.Tk()
        self.root.title(C.TITLE)
        self.root.resizable(False, False)
        self.root.configure(bg="black")
        sx = max(0, (self.root.winfo_screenwidth() - C.SCREEN_W) // 2)
        sy = max(0, (self.root.winfo_screenheight() - C.SCREEN_H) // 2 - 30)
        self.root.geometry("%dx%d+%d+%d" % (C.SCREEN_W, C.SCREEN_H, sx, sy))
        self.canvas = tk.Canvas(self.root, width=C.SCREEN_W, height=C.SCREEN_H, bg="black",
                                highlightthickness=0, borderwidth=0, cursor="crosshair")
        self.canvas.pack()
        self.canvas.focus_set()
        if sys.platform == "darwin":
            # started from Terminal, the window would open behind it: bring it forward
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(400, lambda: self.root.attributes("-topmost", False))
            self.root.focus_force()
        self.input = Input(self.root, self.canvas)
        self.audio = AudioEngine()
        self.settings = Settings()
        self.apply_settings()
        self.saves = SaveManager()
        self.highscores = HighScores()
        self.assets = None                  # filled in by the loading scene
        self.slot = None                    # SaveSlot being played
        self.stack = []
        self._ops = []
        self.hooks = []                     # callables(app) run every frame (tests/tools)
        self.frame = 0
        self.fps = 0.0
        self._fps_count, self._fps_time = 0, time.perf_counter()
        self.running = True
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        self.root.bind("<F12>", lambda _e: self.save_screenshot())

    # ------------------------------------------------------------ settings
    def apply_settings(self):
        self.audio.set_volumes(self.settings["sfx"] / 10.0, self.settings["music"] / 10.0)

    # ------------------------------------------------------------ scene stack
    @property
    def top(self):
        return self.stack[-1] if self.stack else None

    def push(self, scene):
        self._ops.append(("push", scene))

    def pop(self):
        self._ops.append(("pop", None))

    def replace(self, scene):
        self._ops.append(("replace", scene))

    def reset(self, scene):
        """Clear the whole stack and start fresh at `scene`."""
        self._ops.append(("reset", scene))

    def _push_now(self, scene):
        if not scene.transparent:
            for s in self.stack:
                s.hide()
        self.stack.append(scene)
        scene.enter()
        if scene.music:
            self.audio.play_music(scene.music, scene.music_loop)

    def _pop_now(self):
        self.stack.pop().exit()

    def _reveal(self):
        """Show the top scene plus any scenes visible through transparent ones."""
        for s in reversed(self.stack):
            s.show()
            if not s.transparent:
                break

    def _apply_ops(self):
        while self._ops:
            op, scene = self._ops.pop(0)
            if op == "push":
                self._push_now(scene)
            elif op == "pop":
                self._pop_now()
                self._reveal()
                if self.stack:
                    self.stack[-1].resume()
            elif op == "replace":
                self._pop_now()
                self._reveal()
                self._push_now(scene)
            elif op == "reset":
                while self.stack:
                    self._pop_now()
                self._push_now(scene)

    def _visible_scenes(self):
        out = []
        for s in reversed(self.stack):
            out.append(s)
            if not s.transparent:
                break
        return list(reversed(out))

    # ------------------------------------------------------------ loop
    def run(self, first_scene=None):
        if first_scene is None:
            from ..scenes.loading import LoadingScene
            first_scene = LoadingScene(self)
        self.push(first_scene)
        self._apply_ops()
        self._last = time.perf_counter()
        self._acc = 0.0
        self.root.after(1, self._tick)
        self.root.mainloop()

    def _tick(self):
        if not self.running:
            return
        start = time.perf_counter()
        try:
            dt = min(start - self._last, 0.25)
            self._last = start
            self._acc += dt
            steps = 0
            while self._acc >= C.STEP and steps < self.MAX_STEPS and self.stack:
                top = self.stack[-1]
                top.time += C.STEP
                top.update(C.STEP)
                self.input.end_step()
                self._acc -= C.STEP
                steps += 1
                self._apply_ops()
            if steps == self.MAX_STEPS:
                self._acc = 0.0
            for scene in self._visible_scenes():
                scene.render()
            self.audio.update(dt)
            for hook in list(self.hooks):
                hook(self)
            self.frame += 1
            self._fps_count += 1
            if start - self._fps_time >= 1.0:
                self.fps = self._fps_count / (start - self._fps_time)
                self._fps_count, self._fps_time = 0, start
        except Exception:                                   # noqa: BLE001 - report any crash
            self.crash(traceback.format_exc())
            return
        if not self.stack:
            self.quit()
            return
        elapsed = time.perf_counter() - start
        self.root.after(max(1, int((C.STEP - elapsed) * 1000)), self._tick)

    # ------------------------------------------------------------ utilities
    def save_screenshot(self, path=None):
        C.SCREENSHOT_DIR.mkdir(exist_ok=True)
        path = path or C.SCREENSHOT_DIR / screenshot.timestamped_name()
        return screenshot.capture(self.canvas, str(path))

    def crash(self, text):
        sys.stderr.write(text)
        try:
            with open(C.BASE_DIR / "crash.log", "w", encoding="utf-8") as f:
                f.write(text)
        except OSError:
            pass
        if getattr(self, "silent_crash", False):
            self.crashed = text
        else:
            messagebox.showerror(C.TITLE, "The game hit an error and must close.\n"
                                          "Details were written to crash.log.\n\n"
                                 + text.strip().splitlines()[-1])
        self.quit()

    def quit(self):
        if not self.running:
            return
        self.running = False
        try:
            self.audio.close()
        except Exception:                                   # noqa: BLE001
            pass
        self.root.destroy()
