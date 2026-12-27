"""Starts Zombie Defense's Arcade mode inside the web page. The game's own code is used
unchanged; the pieces that can't work in a browser are swapped here, before it loads:

- tkinter      -> tkweb.py
- sound        -> the game still decides what plays; audio.js plays it
- save files   -> options and the visitor's own scores are kept in their browser
- loading      -> sprites come ready-made from the sheets that build.py baked
- title screen -> goes straight to the Arcade map select
- manual       -> web_manual.py has the demo's own pages, tips and pause note
- rules        -> web_lives.py: three lives, and no healing in camp
- weak spots   -> web_crits.py: a boss's next one comes after 3 hits, not 3 seconds
- pacing       -> web_waves.py: hidden waves that overlap and build from easy to hard
- levels       -> web_levels.py: upgrade trees to climb as your XP goes up, drawn by web_tree.py
- drops        -> web_loot.py: useful items first, few loot boxes, and guns in them are rare
- maps         -> web_maps.py: a fourth one, Frozen Pass
- start screen -> web_menu.py: single player or co-op, on every map
- leaderboard  -> web_scores.py: one top 5 per map for all visitors, and the name box
"""
import json
import os
import random
import sys
import time
import types

import tkweb

sys.modules["tkinter"] = tkweb
os.environ["ZD_AUDIO"] = "off"          # no Windows/Mac sound code here

from zombie_defense import config as C                          # noqa: E402
from zombie_defense.engine.pixels import PixelBuffer            # noqa: E402

# pictures drawn while playing (text, HUD parts) skip the PNG step and go over as raw pixels
PixelBuffer.to_photo = lambda self, scale=C.SCALE: tkweb.PhotoImage(self.w, self.h, self.data, scale)

from zombie_defense.content import art_items as AI              # noqa: E402
from zombie_defense.content import assets as assets_module      # noqa: E402
from zombie_defense.engine import app as app_module             # noqa: E402
from zombie_defense.engine import save as save_module           # noqa: E402
from zombie_defense.engine.app import App                       # noqa: E402
from zombie_defense.engine.audio import AudioEngine, _SilentBackend  # noqa: E402
import web_crits                                                # noqa: E402,F401
import web_lives                                                # noqa: E402,F401
import web_levels                                               # noqa: E402,F401
import web_loot                                                 # noqa: E402,F401
import web_manual                                               # noqa: E402,F401
import web_maps                                                 # noqa: E402,F401
import web_menu                                                 # noqa: E402,F401  (before web_scores)
import web_scores                                               # noqa: E402,F401
import web_waves                                                # noqa: E402,F401
from zombie_defense.scenes.arcade import ArcadeSelectScene      # noqa: E402
from zombie_defense.scenes.gameplay import GameplayScene        # noqa: E402


class WebTitle(ArcadeSelectScene):
    """The Arcade map select is the first screen: there is nothing behind it to go back to."""

    def update(self, dt):
        if not self.entry:                  # in the name box it means skip
            self.input.pressed.discard("escape")
        super().update(dt)


_title = types.ModuleType("zombie_defense.scenes.title")
_title.TitleScene = WebTitle
sys.modules["zombie_defense.scenes.title"] = _title


class BakedAssets(assets_module.Assets):
    """The sprites from build.py's sheets. manifest.json says which picture is which."""

    def __init__(self, manifest):
        super().__init__()
        pics = [tkweb.PhotoImage(w, h, None, scale, baked_id=i + 1)
                for i, (_sheet, _x, _y, w, h, scale) in enumerate(manifest["pictures"])]
        tkweb.PhotoImage._next = len(pics) + 1
        self.images = {k: pics[i] for k, i in manifest["images"].items()}
        self.rotated = {k: [pics[i] for i in v] for k, v in manifest["rotated"].items()}
        self.maps = {int(k): pics[i] for k, i in manifest["maps"].items()}
        self.scenes = {k: pics[i] for k, i in manifest["scenes"].items()}
        self.buffers = {"heart": AI.heart()}


# ---------------------------------------------------------------- sound
class WebBackend(_SilentBackend):
    """The game's MusicPlayer does the fades; this passes its orders on."""
    name = "web"
    available = True

    def music_play(self, name, loop, volume):
        tkweb.bridge.musicPlay(name, loop)

    def music_stop(self, name):
        tkweb.bridge.musicStop(name)

    def music_volume(self, name, level):
        tkweb.bridge.musicVolume(name, level)


class WebAudio(AudioEngine):
    """Effects are played by name: the samples themselves stay on the JavaScript side."""

    index = {"sounds": {}, "music": {}}

    def __init__(self):
        super().__init__(WebBackend())
        self.last = {}
        for name in self.index["music"]:
            self.add_music(name, name)

    def sfx(self, name):
        info = self.index["sounds"].get(name)
        if info is None:
            return
        volume, now = self._bus_volume(info[2]), time.perf_counter()
        if volume <= 0.001 or now - self.last.get(name, -1.0) < info[3]:
            return
        self.last[name] = now
        self.call("play_named", name, volume)


WebBackend.play_named = lambda self, name, volume: tkweb.bridge.sfx(name, volume)
app_module.AudioEngine = WebAudio


# ---------------------------------------------------------------- saving
def _key(path):
    """Scores made with the hidden waves are kept apart from the ones made before them."""
    return path.name.replace("highscores", "highscores-waves")


def _read(path):
    try:
        return json.loads(tkweb.bridge.load(_key(path)) or "null")
    except ValueError:
        return None


save_module._read_json = _read
save_module._write_json = lambda path, data: tkweb.bridge.save(_key(path), json.dumps(data))


app = None


def start(bridge, manifest_text):
    global app
    tkweb.bridge = bridge
    manifest = json.loads(manifest_text)
    WebAudio.index = manifest["audio"]
    app = App()
    app.assets = BakedAssets(manifest)
    app.hooks.append(app.highscores.poll)
    app.run(WebTitle(app))
    tkweb.flush()


# ---------------------------------------------------------------- measuring
def stats():
    """What the ?perf readout shows."""
    w = getattr(app.top, "world", None)
    return "%s|%d|%d" % (app.top.__class__.__name__,
                         sum(1 for z in w.zombies if z.alive) if w else 0,
                         w.stats["kills"] if w else 0)


class Bench:
    """A fight that never ends: `count` zombies that don't die, a player that shoots all the
    time, five turrets, and one game step + one drawn frame per call to frame()."""

    KINDS = ["basic", "basic", "basic", "ranged", "fast", "crawler", "bloater", "beefy", "riot"]

    def __init__(self, count, map_index=0):
        self.rng = random.Random(4)
        app._ops.clear()
        app.reset(GameplayScene(app, map_index, mode="arcade"))
        t = time.perf_counter()
        app._apply_ops()
        self.enter_ms = (time.perf_counter() - t) * 1000
        self.scene = app.top
        w = self.world = self.scene.world
        w.waves.update = lambda dt: None                # no extra zombies
        w.player.give_weapon("lmg")
        for spot in w.spots[:5]:
            for _ in range(5):
                spot.upgrade(silent=True)
        for i in range(count):
            route = self.rng.choice(w.map.routes)
            kind = self.rng.choice(self.KINDS)
            w.spawn_zombie(kind, route, 1.0, dist=self.rng.uniform(0.1, 0.8) * route.length)

    def frame(self):
        """One 60th of a second of game plus drawing it. Returns (step ms, draw-prep ms)."""
        w, p, inp = self.world, self.world.player, app.input
        w.camp.hp = w.camp.max_hp
        p.hp = 100
        for z in w.zombies:
            z.hp = z.max_hp
        for spot in w.spots:
            spot.hp = spot.max_hp
        if p.main:
            p.main.reserve = 500
        t = time.perf_counter()
        z = w.zombies[0] if w.zombies else None
        if z:
            inp.mouse_x, inp.mouse_y = int(z.x), int(z.y)
        inp.buttons.add(1)
        self.scene.time += C.STEP
        self.scene.update(C.STEP)
        inp.end_step()
        a = time.perf_counter()
        self.scene.render()
        tkweb.flush()
        b = time.perf_counter()
        return (a - t) * 1000, (b - a) * 1000

    def run(self, frames, draw=None):
        """-> [zombies alive, avg step ms, avg draw-prep ms, worst total ms]"""
        steps = prep = worst = 0.0
        for _ in range(frames):
            s, r = self.frame()
            if draw is not None:
                draw()
            steps += s
            prep += r
            worst = max(worst, s + r)
        alive = sum(1 for z in self.world.zombies if z.alive)
        return [alive, steps / frames, prep / frames, worst]
