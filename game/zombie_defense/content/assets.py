"""Builds every sprite into Tk PhotoImages (with 16 pre-rotated directions)."""
import math
import tkinter as tk

from .. import config as C
from ..engine.pixels import PixelBuffer
from . import art_characters as AC
from . import art_items as AI

ZOMBIE_KINDS = ["basic", "ranged", "fast", "crawler", "bomber", "bloater", "beefy", "riot", "alpha", "boss",
                "queen"]
WEAPON_KINDS = ["pistol", "smg", "shotgun", "rifle", "sniper", "lmg"]
FACING_ANGLE = {"r": 0.0, "d": math.pi / 2, "l": math.pi, "u": -math.pi / 2}


def drop_shadow(buf, dx=2, dy=2, alpha=105):
    """A copy of buf standing on a soft shadow cast down and to the right."""
    out = PixelBuffer(buf.w, buf.h)
    col = (6, 8, 20, alpha)
    w, d = buf.w, buf.data
    for y in range(buf.h - dy):
        for x in range(w - dx):
            if d[(y * w + x) * 4 + 3] > 60:
                out.set(x + dx, y + dy, col)
    out.blit(buf, 0, 0)
    return out


def dir_index(angle):
    step = math.tau / C.DIRECTIONS
    return int(round(angle / step)) % C.DIRECTIONS


class Assets:
    def __init__(self):
        self.images = {}            # name -> PhotoImage
        self.rotated = {}           # name -> [PhotoImage] * DIRECTIONS
        self.buffers = {}           # name -> PixelBuffer (kept for previews / manual)
        self.maps = {}              # map index -> PhotoImage
        self.scenes = {}            # illustration name -> PhotoImage
        self.parts = {}             # animated illustration pieces

    # ------------------------------------------------------------ access
    def img(self, name):
        return self.images[name]

    def rot(self, name, angle):
        return self.rotated[name][dir_index(angle)]


    def map_image(self, game_map):
        """The painted background of a map. Painting one takes a few seconds, so the
        result is kept in cache/maps and reused on later launches."""
        idx = game_map.d.index
        if idx not in self.maps:
            from .art_tiles import MapRenderer, ART_VERSION
            path = C.CACHE_DIR / "maps" / ("map%d_v%d.png" % (idx, ART_VERSION))
            photo = None
            if path.exists():
                try:
                    photo = tk.PhotoImage(file=str(path), format="png").zoom(C.SCALE, C.SCALE)
                except tk.TclError:
                    photo = None
            if photo is None:
                buf = MapRenderer(game_map).render()
                try:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(buf.to_png())
                except OSError:
                    pass
                photo = buf.to_photo()
            self.maps[idx] = photo
        return self.maps[idx]

    def scene_image(self, name):
        """A painted illustration (title, victory, gameover, card0-2), cached in
        cache/scenes like the map backgrounds."""
        if name not in self.scenes:
            from .art_scenes import paint_scene, SCENE_VERSION
            path = C.CACHE_DIR / "scenes" / ("%s_v%d.png" % (name, SCENE_VERSION))
            photo = None
            if path.exists():
                try:
                    photo = tk.PhotoImage(file=str(path), format="png").zoom(C.SCALE, C.SCALE)
                except tk.TclError:
                    photo = None
            if photo is None:
                buf = paint_scene(name)
                try:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(buf.to_png())
                except OSError:
                    pass
                photo = buf.to_photo()
            self.scenes[name] = photo
        return self.scenes[name]

    def title_parts(self):
        """Animated pieces of the title painting: horde frames, flames, fog strips, logo."""
        if "title" not in self.parts:
            from . import art_scenes as S
            horde = [S.title_horde(f) for f in (0, 1)]
            self.parts["title"] = {
                "horde": [[(img.to_photo(), x, y) for img, x, y in frame] for frame in horde],
                "flames": [b.to_photo() for b in S.flame_frames()],
                "fog": [S.fog_strip(3).to_photo(), S.fog_strip(4, h=30, strength=0.35).to_photo()],
                "logo1": S.logo("ZOMBIE", (170, 240, 110), (40, 110, 40), (10, 30, 10),
                                (90, 150, 50), 1).to_photo(),
                "logo2": S.logo("DEFENSE", (250, 110, 80), (120, 20, 20), (40, 0, 0),
                                (150, 10, 10), 2, block=4).to_photo(),
            }
        return self.parts["title"]

    def worn_vest(self, angle):
        """The body armor over the player, turned the same way. Made when it is first needed."""
        if "worn_vest" not in self.parts:
            buf, step = AC.worn_vest(), math.tau / C.DIRECTIONS
            self.parts["worn_vest"] = [buf.rotated(i * step).to_photo() for i in range(C.DIRECTIONS)]
        return self.parts["worn_vest"][dir_index(angle)]

    # ------------------------------------------------------------ building
    def _add(self, name, buf):
        self.buffers[name] = buf
        self.images[name] = buf.to_photo()

    def _add_rotations(self, name, buf, shadow=False):
        self.buffers[name] = buf
        step = math.tau / C.DIRECTIONS
        frames = [buf.rotated(i * step) for i in range(C.DIRECTIONS)]
        if shadow:
            # the moon sits up and to the left: a soft shadow falls down and to the right,
            # added after rotating so it always points the same way
            frames = [drop_shadow(f) for f in frames]
        self.rotated[name] = [f.to_photo() for f in frames]

    def build_steps(self):
        """A list of (label, callable). The loading scene runs them a few per frame."""
        steps = []
        for w in WEAPON_KINDS:
            for frame in range(AC.WALK_FRAMES):
                steps.append(("SURVIVOR", lambda w=w, f=frame: self._add_rotations(
                    "player_%s_%d" % (w, f), AC.player_sprite(w, f), shadow=True)))
        for kind in ZOMBIE_KINDS:
            for frame in range(AC.WALK_FRAMES):
                for armored in (False, True):
                    name = "z_%s_%d_%d" % (kind, frame, int(armored))
                    steps.append(("ZOMBIES", lambda n=name, k=kind, f=frame, a=armored:
                                  self._add_rotations(n, AC.zombie_sprite(k, f, a), shadow=True)))
                    if kind == "riot":
                        name2 = "z_riotns_%d_%d" % (frame, int(armored))
                        steps.append(("ZOMBIES", lambda n=name2, f=frame, a=armored:
                                      self._add_rotations(n, AC.zombie_sprite("riot", f, a,
                                                                              shield=False),
                                                          shadow=True)))
            steps.append(("ZOMBIES", lambda k=kind: self._build_dying(k)))
        steps.append(("ZOMBIES", lambda: self._add_rotations(
            "zflash_riotns", AC.zombie_flash("riot", shield=False), shadow=True)))
        steps.append(("EFFECTS", self._build_effects))
        steps.append(("ITEMS", self._build_items))
        steps.append(("DEFENSES", self._build_defenses))
        return steps

    def _build_dying(self, kind):
        """Hit flash, the two falling frames and the body left behind, all rotated."""
        self._add_rotations("zflash_" + kind, AC.zombie_flash(kind), shadow=True)
        for stage, buf in enumerate(AC.death_frames(kind), 1):
            self._add_rotations("zdie_%s_%d" % (kind, stage), buf, shadow=True)
        self._add_rotations("corpse_" + kind, AC.corpse_sprite(kind))

    def _build_effects(self):
        for f in (0, 1):
            self._add("muzzle_%d" % f, AI.muzzle_flash(f))
        for f in range(3):
            self._add_rotations("slash_%d" % f, AI.slash(f))
            self._add("flame_%d" % f, AI.flame(f))
        for f in range(5):
            self._add("explosion_%d" % f, AI.explosion(f))
            self._add("bigboom_%d" % f, AI.explosion(f, 48))
        for f in range(4):
            self._add("acid_%d" % f, AI.acid_burst(f))
        for f in (0, 1):
            self._add("orb_%d" % f, AI.acid_orb(f))
            self._add("crit_%d" % f, AI.crit_spot(f))
        for v in range(3):
            self._add("blood_%d" % v, AI.blood_splat(v))
        self._add("spit", AI.spit_glob())
        self._add("spark", AI.spark())
        self._add("smoke", AI.smoke_puff())

    def _build_items(self):
        for f in range(4):
            self._add("coin_%d" % f, AI.coin(f))
        self._add("coinbag", AI.coin_bag())
        self._add("ammobox", AI.ammo_box())
        self._add("bandage", AI.bandage())
        self._add("grenade", AI.grenade())
        self._add("grenade_lit", AI.grenade(lit=True))
        self.images["grenade3"] = AI.grenade().to_photo(3)
        self._add("medkit", AI.medkit())
        self._add("lootbox", AI.loot_box())
        self.images["lootbox3"] = AI.loot_box().to_photo(3)
        # greyed-out versions for empty inventory slots on the HUD
        self.images["medkit_dim"] = AI.medkit().tinted((40, 40, 50), 0.75).faded(0.55).to_photo()
        self.images["grenade_dim"] = AI.grenade().tinted((40, 40, 50), 0.75).faded(0.55).to_photo()
        self.images["medkit3"] = AI.medkit().to_photo(3)
        self._add("vest", AI.vest())
        self.images["vest3"] = AI.vest().to_photo(3)
        self._add("heart", AI.heart())
        self._add("tent_icon", AI.tent_icon())
        self._add("skull", AI.skull_icon())
        self._add("bullet_icon", AI.bullet_icon())
        for kind in WEAPON_KINDS + ["knife"]:
            buf = AI.weapon_icon(kind)
            self.buffers["wicon_" + kind] = buf
            self.images["wicon_" + kind] = buf.to_photo(2)
            self.images["wicon3_" + kind] = buf.to_photo(3)
            self.images["wicon_dim_" + kind] = buf.tinted((40, 40, 50), 0.6).to_photo(2)
        for kind in ZOMBIE_KINDS:                    # portraits for the manual
            buf = self.buffers["z_%s_0_0" % kind].rotated(-math.pi / 2)
            self.images["portrait_" + kind] = buf.to_photo(2 if kind in ("boss", "queen") else 3)
        self.images["portrait_riot_armor"] = self.buffers["z_riot_0_1"].rotated(
            -math.pi / 2).to_photo(3)
        self.images["portrait_player"] = self.buffers["player_rifle_0"].rotated(
            -math.pi / 2).to_photo(3)

    def _build_defenses(self):
        self._add("pad", AI.defense_pad(False))
        self._add("pad_hi", AI.defense_pad(True))
        for facing, ang in FACING_ANGLE.items():
            self._add("claymore_" + facing, AI.claymore().rotated(ang))
            self.images["claymore_dim_" + facing] = AI.claymore().rotated(ang).tinted(
                (40, 40, 50), 0.6).faded(0.6).to_photo()
            for loaded in range(3):
                self._add("strap_%s_%d" % (facing, loaded), AI.shotgun_trap(loaded).rotated(ang))
            # broken (needs repair) versions: dark and faded
            self.images["strap_dim_" + facing] = AI.shotgun_trap(0).rotated(ang).tinted(
                (30, 26, 24), 0.6).faded(0.7).to_photo()
        for level in (3, 4, 5):
            self._add("tbase_%d" % level, AI.turret_base(level))
            self._add_rotations("thead_%d" % level, AI.turret_head(level))
            self.images["tbase_dim_%d" % level] = AI.turret_base(level).tinted(
                (30, 26, 24), 0.6).faded(0.7).to_photo()
            head = AI.turret_head(level).tinted((30, 26, 24), 0.6).faded(0.7)
            step = math.tau / C.DIRECTIONS
            self.rotated["thead_dim_%d" % level] = [head.rotated(i * step).to_photo()
                                                    for i in range(C.DIRECTIONS)]
        for theme in ("forest", "wasteland"):
            for opened in (0, 1):
                self._add("tunnel_%s_%d" % (theme, opened), AI.tunnel_mouth(opened, theme))
        # shop / manual icons for each defense phase
        self.images["icon_claymore"] = AI.claymore().to_photo(3)
        self.images["icon_strap"] = AI.shotgun_trap(2).to_photo(3)
        for level in (3, 4, 5):
            icon = PixelBuffer(22, 22)
            icon.blit(AI.turret_base(level), 3, 3)
            icon.blit(AI.turret_head(level), 0, 0)
            self.images["icon_turret_%d" % level] = icon.to_photo(3)
