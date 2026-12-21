"""The in-game screen: world + HUD + shop, with auto-save and dynamic music."""
from ..content import story as ST
from ..content.maps import MAPS
from ..engine.scene import Scene
from ..game.hud import HUD
from ..game.radio import Radio
from ..game.world import World
from .shop import ShopOverlay


class MusicDirector:
    """Picks the soundtrack from what is happening in the game."""

    def __init__(self, scene):
        self.scene = scene
        self.hold = 0.0

    def desired(self):
        w = self.scene.world
        if any(z.is_boss and z.alive for z in w.zombies):
            return "boss"
        if w.waves.state != "active":
            return "build"
        if w.camp.hp / w.camp.max_hp < 0.3:
            return "danger"
        level = w.waves.intensity()                       # intensity follows the difficulty
        return "combat1" if level <= 5 else ("combat2" if level <= 10 else "combat3")

    def sting(self, name, hold=2.0):
        """Play a short jingle and keep the main track quiet for a moment."""
        self.scene.audio.sfx(name)
        self.hold = hold
        self.scene.audio.music.stop()

    def update(self, dt):
        if self.hold > 0:
            self.hold -= dt
            return
        self.scene.audio.play_music(self.desired())


class GameplayScene(Scene):
    def __init__(self, app, map_index, resume=None, mode="campaign"):
        super().__init__(app)
        self.mapdef = MAPS[map_index]
        self.mode = mode                # "campaign" or "arcade"
        self.resume_run = resume
        self.ending = None          # ("victory" | "defeat", seconds left)
        self.save_clock = 0.0

    def enter(self):
        self.world = World(self, self.mapdef, self.resume_run, self.mode)
        self.hud = HUD(self, self.world)
        self.radio = Radio(self)
        self.shop = None
        self.music_dir = MusicDirector(self)
        if self.mode == "arcade":
            best = self.app.highscores.best(self.mapdef.index)
            self.hud.show_banner("ARCADE", "%s - HIGH SCORE %d XP" % (self.mapdef.name, best), time=3.5)
            return
        wave = self.world.waves.wave
        self.hud.show_banner(self.mapdef.name, "WAVE %d - BUILD YOUR DEFENSES" % wave, time=3.5)
        self.story = story = ST.RADIO[self.mapdef.index]
        # Kate is on the air from the start of a night, except: in the Meadow she only
        # finds you on her first wave line, and in the Wasteland her radio is dead
        self.kate_wave = min(story["waves"]) if story.get("arrive") and story["waves"] else 0
        if story.get("silent") or (story.get("arrive") and not story["waves"]):
            self.kate_wave = None
        fresh = self.resume_run is None
        if self.kate_on(wave):
            lines = story["start"] if fresh else ST.RADIO_RESUME
            if fresh or wave > self.kate_wave:     # on her arrival wave she introduces herself
                self.radio.say(lines, delay=ST.RADIO_DELAY)
        self.autosave()

    def kate_on(self, wave):
        """Is Ranger Kate on the air on this wave?"""
        return self.kate_wave is not None and wave >= self.kate_wave

    def resume(self):
        self.music_dir.hold = 0.0
        self.world.shake_enabled = self.app.settings["shake"]

    # ------------------------------------------------------------ saving
    def autosave(self):
        slot = self.app.slot
        if slot is None or self.mode == "arcade":
            return
        slot.run = self.world.to_run()
        slot.play_time += self.save_clock
        self.save_clock = 0.0
        i = self.mapdef.index
        slot.best_wave[i] = max(slot.best_wave[i], self.world.waves.wave - 1)
        self.app.saves.write(slot)

    def record_ending(self, won):
        if self.mode == "arcade":
            w = self.world
            # freeze the run's numbers now: the world keeps moving during the end banner
            self.final = (w.waves.level, w.waves.elapsed, w.stats["xp"], w.stats["kills"])
            self.place = self.app.highscores.add(self.mapdef.index, w.stats["xp"], w.waves.elapsed,
                                                 w.stats["kills"], w.waves.level)
            return
        slot = self.app.slot
        if slot is None:
            return
        i = self.mapdef.index
        slot.play_time += self.save_clock
        self.save_clock = 0.0
        slot.total_kills += self.world.stats["kills"]
        if won:
            slot.cleared[i] = True
            slot.best_wave[i] = self.mapdef.waves
            slot.unlocked = min(len(MAPS), max(slot.unlocked, i + 2))
            slot.run = None
        else:
            slot.best_wave[i] = max(slot.best_wave[i], self.world.waves.wave - 1)
        self.app.saves.write(slot)

    # ------------------------------------------------------------ shop
    def toggle_shop(self):
        if self.shop:
            self.shop.close()
            self.shop = None
            self.world.player.controls_locked = False
        elif self.world.player.alive_player and self.world.camp.contains(self.world.player):
            self.shop = ShopOverlay(self)
            self.world.player.controls_locked = True

    # ------------------------------------------------------------ loop
    def update(self, dt):
        inp = self.input
        self.save_clock += dt
        if self.ending is None:
            if inp.hit("escape") and not self.shop:
                from .pause import PauseScene
                self.app.push(PauseScene(self.app, self))
                return
            if self.shop:
                if inp.hit("escape", "b") or not self.world.player.alive_player:
                    self.toggle_shop()
                else:
                    self.shop.update()
            elif inp.hit("b"):
                self.toggle_shop()
            if inp.hit("return", "kp_enter") and not self.shop:
                self.world.waves.skip_build()
        self.world.update(dt)
        self.hud.update(dt)
        self.radio.update(dt)
        self.handle_events()
        if self.ending:
            kind, left = self.ending
            left -= dt
            self.ending = (kind, left)
            if left <= 0:
                self.finish(kind)
        else:
            self.music_dir.update(dt)

    def radio_events(self):
        """Ranger Kate reacts to what happens (campaign only)."""
        w = self.world
        story = self.story
        if not self.kate_on(w.waves.wave):          # not on the air yet, or her radio is dead
            return
        for name, data in w.events:
            if name == "wave_start":
                self.radio.say(story["waves"].get(data, []))
            elif name == "boss" and data in story:
                self.radio.say_once_in(data, 9999, story[data])
            elif name == "tunnel_rumble" and "tunnel" in story:
                self.radio.say(story["tunnel"])
            elif name == "player_dead":
                self.radio.say_once_in("down", 60, ST.RADIO_DOWN, chance=0.6)
        if (w.waves.state == "active" and w.camp.hp < w.camp.max_hp * 0.3
                and self.ending is None):
            self.radio.say_once_in("camp", 90, ST.RADIO_CAMP_LOW)

    def handle_events(self):
        w = self.world
        if self.mode != "arcade":
            self.radio_events()
        for name, data in w.events:
            if name == "wave_start":
                boss = w.waves.boss_wave
                self.hud.show_banner("WAVE %d" % data, "BOSS WAVE!" if boss else
                                     "HERE THEY COME", (255, 120, 100) if boss else (240, 240, 240))
                self.music_dir.sting("sting_wave", 1.6)
            elif name == "boss" and data == "queen":
                self.hud.show_banner("BROOD QUEEN", "SHOOT DOWN HER ORBS - HIDE BEHIND WALLS",
                                     (150, 230, 120))
                self.audio.sfx("queen_roar")
            elif name == "boss":
                self.hud.show_banner("ABOMINATION", "HIT THE GLOWING WEAK SPOT", (230, 120, 230))
                self.audio.sfx("boss_roar")
            elif name == "wave_clear":
                wave, reward = data
                self.hud.show_banner("WAVE %d CLEARED" % wave, "+%d COINS" % reward,
                                     (255, 220, 90))
                self.music_dir.sting("sting_clear", 2.5)
            elif name == "arcade_start":
                self.hud.show_banner("HERE THEY COME", "IT ONLY GETS HARDER", (255, 120, 100))
                self.music_dir.sting("sting_wave", 1.6)
            elif name == "tunnel_rumble":
                self.hud.show_banner("THE GROUND IS SHAKING", "SOMETHING IS DIGGING TOWARD THE CAMP",
                                     (230, 170, 90), 2.6)
                self.audio.music.stop()
                self.music_dir.hold = 5.0
            elif name == "tunnel_open":
                self.hud.show_banner("A TUNNEL HAS OPENED!", "ZOMBIES WILL CRAWL OUT OF IT NOW",
                                     (240, 80, 70), 3.0)
                self.audio.sfx("boss_roar")
            elif name == "build_phase":
                self.autosave()
            elif name == "victory" and self.ending is None:
                self.ending = ("victory", 3.0)
                self.world.player.controls_locked = True
                self.record_ending(True)
            elif name == "camp_destroyed" and self.ending is None:
                self.ending = ("defeat", 2.5)
                self.world.player.controls_locked = True
                self.hud.show_banner("THE CAMP HAS FALLEN", "", (240, 80, 70), 3.0)
                self.audio.stop_music()
                self.audio.sfx("camp_destroyed")
                self.record_ending(False)
            elif name == "player_dead":
                self.hud.show_banner("YOU ARE DOWN", "", (240, 80, 70), 1.5)
                if data:
                    self.hud.show_coin_loss(data)
        w.events.clear()

    def finish(self, kind):
        if self.shop:
            self.toggle_shop()
        stats = dict(self.world.stats)
        stats["wave"] = self.world.waves.wave
        if self.mode == "arcade":
            from .arcade import ArcadeOverScene
            stats["level"], stats["time"], stats["xp"], stats["kills"] = self.final
            self.app.replace(ArcadeOverScene(self.app, self.mapdef.index, stats,
                                             getattr(self, "place", None)))
            return
        if kind == "victory":
            from .results import VictoryScene
            victory = VictoryScene(self.app, self.mapdef.index, stats)
            if self.mapdef.index == len(MAPS) - 1:          # the last map: the ending first
                from .story import StoryScene
                self.app.replace(StoryScene(self.app, ST.ENDING, "ending",
                                            lambda: self.app.replace(victory)))
            else:
                self.app.replace(victory)
        else:
            from .results import GameOverScene
            self.app.replace(GameOverScene(self.app, self.mapdef.index, stats))

    def render(self):
        self.world.render()
        self.hud.render()
        self.radio.render(self.time)
