"""Builds docs/ : everything a web server needs to host the browser version.
(It is called docs/ because that is the folder name GitHub Pages can publish.)

    python build.py             everything
    python build.py coop        only the co-op page

It reads the game from game/, draws every sprite once with the game's own art code, packs
them into picture sheets, and copies the game's Python files and the web page. docs/ is
plain static files, including Python itself (Pyodide), so the page needs nothing from
other sites. The first build downloads Pyodide once into .cache/.
"""
import hashlib
import io
import json
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GAME = HERE / "game"
WEB, SITE = HERE / "web", HERE / "docs"
SHEET = 2048
sys.dont_write_bytecode = True
sys.path[:0] = [str(WEB), str(GAME)]

import tkweb                                                    # noqa: E402
sys.modules["tkinter"] = tkweb
from zombie_defense import config as C                          # noqa: E402
from zombie_defense.engine.pixels import PixelBuffer, encode_png  # noqa: E402
from zombie_defense.engine.synth import read_wav               # noqa: E402

PixelBuffer.to_photo = lambda self, scale=C.SCALE: tkweb.PhotoImage(self.w, self.h, self.data, scale)

from zombie_defense.content.art_scenes import paint_scene       # noqa: E402
from zombie_defense.content.art_tiles import MapRenderer        # noqa: E402
from zombie_defense.content.assets import Assets                # noqa: E402
from zombie_defense.content.maps import MAPS                    # noqa: E402
import web_maps                                                 # noqa: E402  (adds a map)
from zombie_defense.content.sound import sound_steps            # noqa: E402
from zombie_defense.game.tilemap import GameMap                 # noqa: E402

SCENES = ["title", "card0", "card1", "card2", "card3", "victory", "gameover"]     # what Arcade shows
# what Arcade plays, in the order it is downloaded
TRACKS = ["menu", "build", "combat1", "combat2", "danger", "boss", "combat3", "gameover"]

# Python for the browser. Only its core files are needed: the game uses the standard library.
PYODIDE = "0.29.0"
PYODIDE_URL = "https://registry.npmjs.org/pyodide/-/pyodide-%s.tgz" % PYODIDE
PYODIDE_SHA256 = "52ea0e976b6e8373ef911f21cb3751ea50b03eb423b093fbfa21ffc27e842f01"
PYODIDE_FILES = ["pyodide.mjs", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip",
                 "pyodide-lock.json"]


class Sheets:
    """Packs pictures into sheets in rows, and remembers where each one went."""

    def __init__(self):
        self.pictures = []          # [sheet, x, y, w, h, scale] per picture
        self.files = []
        self.seen = {}

    def add_all(self, photos):
        """-> index of each photo. Same-looking pictures are stored once."""
        todo = {}
        for p in photos:
            key = (p.w, p.h, p.scale, p.rgba)
            if key not in self.seen and key not in todo:
                todo[key] = p
        x = y = row = 0
        data, used = bytearray(SHEET * SHEET * 4), 0
        for key, p in sorted(todo.items(), key=lambda kv: (-kv[1].h, -kv[1].w)):
            if x + p.w > SHEET:
                x, y, row = 0, y + row, 0
            if y + p.h > SHEET:
                self.write(SHEET, used, data)
                data, used, x, y, row = bytearray(SHEET * SHEET * 4), 0, 0, 0, 0
            for r in range(p.h):
                i = ((y + r) * SHEET + x) * 4
                data[i:i + p.w * 4] = p.rgba[r * p.w * 4:(r + 1) * p.w * 4]
            self.seen[key] = len(self.pictures)
            self.pictures.append([len(self.files), x, y, p.w, p.h, p.scale])
            x, row, used = x + p.w, max(row, p.h), max(used, y + p.h)
        if used:
            self.write(SHEET, used, data)
        return [self.seen[(p.w, p.h, p.scale, p.rgba)] for p in photos]

    def add_whole(self, w, h, rgba, scale=C.SCALE):
        self.pictures.append([len(self.files), 0, 0, w, h, scale])
        self.write(w, h, rgba)
        return len(self.pictures) - 1

    def write(self, w, h, data):
        name, pixels = "sheet%d.png" % len(self.files), bytes(data[:w * h * 4])
        (SITE / name).write_bytes(encode_png(w, h, pixels))
        self.files.append(versioned(name, pixels))


def versioned(name, data):
    """The file's address with a short hash of what is in it. Browsers and Cloudflare may hold on
    to files for hours; a changed file gets a new address, so old and new ones never mix."""
    return "%s?v=%s" % (name, hashlib.sha256(data).hexdigest()[:10])


# ---------------------------------------------------------------- sound
BLOCK = 32


def pack(samples):
    """16-bit samples -> 8 bits each. Every 32 samples share a step size, so quiet sounds stay
    as clean as loud ones: one byte of step size, then 32 values (audio.js unpacks them)."""
    out = bytearray()
    for i in range(0, len(samples), BLOCK):
        part = samples[i:i + BLOCK]
        step = min(256, max(1, -(-max(max(part), -min(part)) // 127)))
        out.append(step - 1)
        for s in part:
            out.append(max(-128, min(127, round(s / step))) & 255)
        out.extend(bytes(BLOCK - len(part)))
    return out


class Recorder:
    """Stands in for the game's AudioEngine while its loading steps run."""

    def __init__(self):
        self.sounds, self.music = {}, {}

    def add_sound(self, name, samples, bus="sfx", gap=0.03):
        self.sounds[name] = (samples, bus, gap)

    def add_music(self, name, path):
        self.music[name] = path


def bake_sound():
    """The game's own synthesizer makes the sounds (kept in game/cache after the first time)."""
    rec = Recorder()
    for _label, fn in sound_steps(rec):
        fn()
    index, data = {"sounds": {}, "music": {}, "files": {}}, bytearray()
    for name, (samples, bus, gap) in rec.sounds.items():
        index["sounds"][name] = [len(data), len(samples), bus, gap]
        data += pack(samples)
    (SITE / "sounds.bin").write_bytes(data)
    index["files"]["sounds"] = versioned("sounds.bin", data)
    for name in TRACKS:
        samples = read_wav(rec.music[name])
        index["music"][name] = len(samples)
        file, packed = "music_%s.bin" % name, pack(samples)
        (SITE / file).write_bytes(packed)
        index["files"][name] = versioned(file, packed)
    print("  %d sounds, %d music tracks" % (len(rec.sounds), len(TRACKS)))
    return index


def bake():
    assets = Assets()
    steps = assets.build_steps()
    for i, (_label, fn) in enumerate(steps):
        fn()
        if i % 40 == 0:
            print("  sprites %d/%d" % (i, len(steps)))
    sheets = Sheets()
    names = list(assets.images)
    ids = sheets.add_all([assets.images[n] for n in names]
                         + [p for v in assets.rotated.values() for p in v])
    out = {"images": dict(zip(names, ids)), "rotated": {}, "maps": {}, "scenes": {},
           "map_names": [m.name for m in MAPS]}
    k = len(names)
    for n, v in assets.rotated.items():
        out["rotated"][n] = ids[k:k + len(v)]
        k += len(v)
    for m in MAPS:
        print("  map", m.name)
        b = MapRenderer(GameMap(m)).render()
        out["maps"][m.index] = sheets.add_whole(b.w, b.h, b.data)
    for n in SCENES:
        b = web_maps.paint_card(int(n[4:])) if n.startswith("card") else paint_scene(n)
        out["scenes"][n] = sheets.add_whole(b.w, b.h, b.data)
    out["audio"] = bake_sound()
    out["pictures"], out["sheets"] = sheets.pictures, sheets.files
    (SITE / "manifest.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")


def copy_pyodide():
    """Puts Pyodide's core files in docs/pyodide/, downloading the package the first time."""
    cache = HERE / ".cache" / ("pyodide-%s.tgz" % PYODIDE)
    if not cache.exists():
        print("downloading Pyodide %s" % PYODIDE)
        cache.parent.mkdir(exist_ok=True)
        with urllib.request.urlopen(PYODIDE_URL) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() != PYODIDE_SHA256:
            sys.exit("the Pyodide download does not match its checksum")
        cache.write_bytes(data)
    out = SITE / "pyodide"
    out.mkdir()
    with tarfile.open(fileobj=io.BytesIO(cache.read_bytes())) as tar:
        for name in PYODIDE_FILES:
            (out / name).write_bytes(tar.extractfile("package/" + name).read())


def stamp(page, *names, folder=SITE):
    """Point `page` at the current version of each file it names (from `folder`)."""
    text = (SITE / page).read_text(encoding="utf-8")
    for name in names:
        if text.count(name + '"') != 1:
            sys.exit("%s should name %s exactly once" % (page, name))
        text = text.replace(name + '"', versioned(name, (folder / name).read_bytes()) + '"')
    (SITE / page).write_text(text, encoding="utf-8")


def copy_coop():
    """The two-player page, in docs/coop/. It draws with the files next to it, so it is made last.
    The game itself runs on the server for that one: see coop/."""
    out = SITE / "coop"
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(WEB / "coop", out)
    stamp("coop/coop.js", "tkcanvas.js", "audio.js", "keys.js", "manifest.json")
    stamp("coop/index.html", "coop.js", folder=out)


def main():
    if sys.argv[1:] == ["coop"]:                # only that page: nothing else in docs/ changes
        copy_coop()
        return
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    bake()
    with zipfile.ZipFile(SITE / "game.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted((GAME / "zombie_defense").rglob("*.py")):
            z.write(p, p.relative_to(GAME).as_posix())
        for name in ("tkweb.py", "web_main.py", "web_manual.py", "web_lives.py",
                     "web_waves.py", "web_crits.py", "web_levels.py", "web_tree.py", "web_scores.py",
                     "web_maps.py", "web_menu.py", "web_loot.py", "web_hardened.py"):
            z.write(WEB / name, name)
    for name in ("index.html", "tkcanvas.js", "audio.js", "keys.js", "main.js"):
        shutil.copy(WEB / name, SITE / name)
    stamp("main.js", "tkcanvas.js", "audio.js", "keys.js", "manifest.json", "game.zip")
    stamp("index.html", "main.js")              # last: it names the finished main.js
    copy_pyodide()
    copy_coop()
    size = sum(p.stat().st_size for p in SITE.rglob("*") if p.is_file())
    (SITE / ".nojekyll").write_text("")         # GitHub Pages: serve the files as they are
    print("docs/ ready: %d files, %.1f MB" % (len([p for p in SITE.rglob("*") if p.is_file()]), size / 1e6))


if __name__ == "__main__":
    main()
