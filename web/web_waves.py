"""The demo's hidden waves: a set number of zombies, then once they are all dead a short
break with nothing coming, to regroup and build. The game never mentions any of it. Importing
this file switches it on; the desktop game keeps the pacing in ArcadeDirector."""
import random

from zombie_defense.game import world as world_module
from zombie_defense.game.waves import ArcadeDirector


class WaveDirector(ArcadeDirector):
    """`state` stays "active" through the breaks: "build" would bring up the countdown and
    change the music. `phase` is "push" during a wave and "lull" during a break."""

    BREAK = (10.0, 15.0)        # seconds with no zombies at all, picked at random
    SIZE_FIRST = 16             # zombies in the first wave ...
    SIZE_STEP = 5               # ... how many more in each one after it ...
    SIZE_MAX = 60               # ... and the most there can be
    LEVELS_PER_WAVE = 2
    BOSS_EVERY = 3              # waves
    CLEAR_MAX = 90.0            # the break comes this long after the last spawn even if
                                # zombies are left, so a straggler can't hold up the run

    def __init__(self, world):
        super().__init__(world)
        self.number = 0
        self.start_wave()

    def start_wave(self):
        self.number += 1
        self.phase, self.phase_t = "push", 0.0
        self.size = min(self.SIZE_MAX, self.SIZE_FIRST + self.SIZE_STEP * (self.number - 1))
        self.left = self.size           # still to spawn
        self.halfway = False
        self.spawn_timer = 1.0

    def start_break(self):
        self.phase, self.phase_t = "lull", 0.0
        self.break_time = random.uniform(*self.BREAK)

    @property
    def level(self):
        return 1 + self.LEVELS_PER_WAVE * (self.number - 1)

    def intensity(self):
        """The music steps up halfway through a wave, so it never gives away the start of one."""
        behind = 0 if self.halfway else self.LEVELS_PER_WAVE
        return min(15.0, max(1.0, float(self.level - behind)))

    def update(self, dt):
        if self.state == "build":
            super().update(dt)          # the build time before the first zombie
            return
        self.elapsed += dt
        self.phase_t += dt
        if self.in_lull:
            if self.phase_t >= self.break_time:
                self.start_wave()
        elif self.left > 0:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0 and self.remaining < self.MAX_ALIVE:
                self.spawn_group()
                self.phase_t = 0.0      # counts from the last spawn
        elif self.remaining == 0 or self.phase_t >= self.CLEAR_MAX:
            self.start_break()

    def spawn_group(self):
        lvl, tunnel = self.level, self.world.tunnel
        self.spawn_timer = max(0.28, 2.4 - 0.12 * lvl) * random.uniform(0.6, 1.4)
        kind, route = self.pick_kind(), self.next_route()
        armor = random.random() < self.composer.armor_chance_at(lvl)
        count = 3 if kind == "fast" and random.random() < 0.35 else 1       # runners come in packs
        if tunnel and tunnel.state == "open" and random.random() < 0.15:
            route = self.world.map.tunnel_route
            count = max(count, random.randint(2, 3))
            tunnel.puff()
        count = min(count, self.left)
        for _ in range(count):
            self.world.spawn_zombie(kind, route, self.hp_mult(), armor)
        self.left -= count
        if not self.halfway and self.left <= self.size // 2:
            self.halfway = True
            self.reach_halfway()

    def reach_halfway(self):
        """The big moments come mid-wave, never as one starts or during a break."""
        tunnel = self.world.tunnel
        if (tunnel and tunnel.state == "sealed"
                and self.level >= self.world.mapdef.tunnel["arcade_level"]):
            tunnel.schedule(0.0)
        if self.number % self.BOSS_EVERY == 0:
            self.spawn_boss()


world_module.ArcadeDirector = WaveDirector
