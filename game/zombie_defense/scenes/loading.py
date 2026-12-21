"""Boot screen: builds sprites and (on first run) synthesizes the soundtrack."""
import random
import time

from .. import config as C
from ..content.assets import Assets
from ..content.maps import MAPS
from ..engine.scene import Scene
from ..engine.ui import Text, Bar
from ..game.tilemap import GameMap

TIPS = [
    "TIP: HOLD E ON A DEFENSE SPOT TO BUILD OR UPGRADE IT.",
    "TIP: STAND IN CAMP FOR 5 SECONDS TO REFILL YOUR AMMO.",
    "TIP: CRAWLERS SLIP PAST TRAPS. UPGRADE TO TURRETS!",
    "TIP: SHOOT BLOATERS WHEN THEY ARE IN A CROWD.",
    "TIP: RIOT ZOMBIES ARE WEAK FROM THE SIDE AND BACK.",
]


class LoadingScene(Scene):
    BUDGET = 0.03          # seconds of work per frame, keeps the window responsive

    def enter(self):
        self.app.assets = Assets()
        self.steps = self.app.assets.build_steps()
        for m in MAPS:                  # painted once, then loaded from cache/maps
            self.steps.append(("MAPS", lambda m=m: self.app.assets.map_image(GameMap(m))))
        from ..content.art_scenes import SCENES
        for name in SCENES:             # illustrations, also cached (cache/scenes)
            self.steps.append(("ART", lambda n=name: self.app.assets.scene_image(n)))
        self.steps.append(("ART", self.app.assets.title_parts))
        from ..content.sound import sound_steps
        self.steps += sound_steps(self.app.audio)
        self.total = len(self.steps)
        self.done = 0
        tags = self.tags()
        cx = C.SCREEN_W // 2
        Text(self.canvas, tags, cx, 250, "ZOMBIE DEFENSE", (120, 220, 90), 6, "n",
             gradient=True, outline=(0, 0, 0))
        self.label = Text(self.canvas, tags, cx, 420, "LOADING...", C.UI_TEXT, 2, "n")
        self.bar = Bar(self.canvas, tags, cx - 250, 460, 500, 18, "#60c040", "#102010")
        Text(self.canvas, tags, cx, 560, random.choice(TIPS), C.UI_DIM, 2, "n")
        self.bar.set(0)

    def update(self, dt):
        start = time.perf_counter()
        while self.steps and time.perf_counter() - start < self.BUDGET:
            label, fn = self.steps.pop(0)
            self.label.set("BUILDING %s..." % label)
            fn()
            self.done += 1
        self.bar.set(self.done / max(1, self.total))
        if not self.steps:
            from .title import TitleScene
            self.app.replace(TitleScene(self.app))
