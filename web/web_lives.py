"""The demo's survival rules: three lives, and the camp doesn't heal you. The only ways to get
health back are medkits and bandages. Importing this file switches the rules on; the desktop
game never does."""
from zombie_defense import config as C
from zombie_defense.content import art_hud as HA
from zombie_defense.engine.ui import Text
from zombie_defense.game import world as world_module
from zombie_defense.game.camp import Camp
from zombie_defense.game.hud import DIM, HUD, RED
from zombie_defense.game.player import Player
from zombie_defense.scenes import gameplay

LIVES = 3
SAFE_TIME = 3.0                 # seconds of protection after a respawn

Camp.heal_rate = 0.0


class LivesPlayer(Player):
    def __init__(self, world, x, y):
        super().__init__(world, x, y)
        self.lives = LIVES
        self.safe_left = 0.0                        # can't be hurt just after respawning

    def hurt(self, amount):
        if self.safe_left <= 0:
            super().hurt(amount)

    def die(self):
        self.lives -= 1
        super().die()
        if self.lives <= 0:
            self.respawn_left = 999.0               # no way back: the run is ending

    def respawn(self):
        super().respawn()
        self.safe_left = SAFE_TIME

    def update(self, dt):
        self.safe_left = max(0.0, self.safe_left - dt)
        super().update(dt)

    def render(self):
        super().render()
        if self.safe_left > 0 and self.safe_left % 0.24 < 0.1:
            self.sprite.hide()                      # blinks while protected


class LivesHUD(HUD):
    """Adds a row of hearts under the health plate."""

    def __init__(self, scene, world):
        super().__init__(scene, world)
        c, tags, images = self.canvas, scene.tags("hud"), self.assets.images
        if "life" not in images:
            heart = self.assets.buffers["heart"]
            images["life"] = heart.to_photo(C.SCALE)
            images["life_lost"] = heart.tinted("#30343c", 0.85).to_photo(C.SCALE)
        c.create_image(6, 66, anchor="nw", image=HA.plate(174, 36), tags=tags)
        Text(c, tags, 18, 77, "LIVES", DIM, 2)
        self.life_icons = [c.create_image(94 + i * 26, 76, anchor="nw", image=images["life"], tags=tags)
                           for i in range(LIVES)]

    def render(self):
        super().render()
        for i, item in enumerate(self.life_icons):
            on = i < self.world.player.lives
            self.canvas.itemconfigure(item, image=self.assets.images["life" if on else "life_lost"])

    def down_text(self, p):
        return super().down_text(p) if p.lives > 0 else ""


class LivesGameplayScene(gameplay.GameplayScene):
    def handle_events(self):
        died = any(name == "player_dead" for name, _data in self.world.events)
        super().handle_events()                     # shows the banner and the coins you dropped
        if not died or self.ending:                 # the camp fell first: that ending stands
            return
        lives = self.world.player.lives
        if lives > 0:
            left = "%d LIVES LEFT" % lives if lives > 1 else "THIS IS YOUR LAST LIFE"
            self.hud.show_banner("YOU ARE DOWN", left, RED, 2.5)
            return
        if self.shop:
            self.toggle_shop()
        self.ending = ("defeat", 2.5)
        self.world.player.controls_locked = True
        self.hud.show_banner("OUT OF LIVES", "", RED, 3.0)
        self.audio.stop_music()
        self.record_ending(False)


world_module.Player = LivesPlayer
gameplay.HUD = LivesHUD
gameplay.GameplayScene = LivesGameplayScene
