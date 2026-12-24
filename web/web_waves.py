"""The demo's hidden waves: a set number of zombies, easy ones first and the hardest last, then
a few seconds with nothing new coming. The game never mentions any of it. Importing this file
switches it on; the desktop game keeps the pacing in ArcadeDirector."""
import random

from zombie_defense.game import world as world_module
from zombie_defense.game.waves import BOMBER_ARCADE_MAX, UNLOCK, WEIGHT, ArcadeDirector


class WaveDirector(ArcadeDirector):
    """`state` stays "active" through the breaks: "build" would bring up the countdown and
    change the music. `phase` is "push" during a wave and "lull" during a break."""

    BREAK = (5.0, 7.0)          # seconds with no new zombies, picked at random
    SIZE_FIRST = 30             # zombies in the first wave ...
    SIZE_STEP = 10              # ... how many more in each one after it ...
    SIZE_MAX = 140              # ... and the most there can be
    LEVELS_PER_WAVE = 2
    GAP_MIN = 0.55              # seconds between spawns at the very fastest
    GAP_RAMP = (1.25, 0.75)     # spawn-gap multiplier at the start / end of a wave
    BOSS_EVERY = 3              # waves
    BOSS_AT = 0.75              # how far into the wave the boss comes
    CLEAR = 3                   # the break starts once this few are left and no boss is alive ...
    CLEAR_MAX = 60.0            # ... or this long after the last spawn, so nothing holds up the run

    def __init__(self, world):
        super().__init__(world)
        self.number = 0
        self.start_wave()

    def start_wave(self):
        self.number += 1
        self.phase, self.phase_t = "push", 0.0
        self.size = min(self.SIZE_MAX, self.SIZE_FIRST + self.SIZE_STEP * (self.number - 1))
        self.left = self.size           # still to spawn
        self.halfway = self.boss_sent = False
        self.spawn_timer = 1.0

    def start_break(self):
        self.phase, self.phase_t = "lull", 0.0
        self.break_time = random.uniform(*self.BREAK)

    @property
    def level(self):
        return 1 + self.LEVELS_PER_WAVE * (self.number - 1)

    @property
    def progress(self):
        """How much of the wave has spawned, 0 to 1."""
        return 1.0 - self.left / self.size

    @property
    def cleared(self):
        return (self.remaining <= self.CLEAR
                and not any(z.is_boss and z.alive for z in self.world.zombies))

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
        elif self.cleared or self.phase_t >= self.CLEAR_MAX:
            self.start_break()

    def pick_kind(self):
        """Walkers open the wave. The tougher kinds join one by one, in the order the game
        unlocks them, and the easy ones thin out as they do."""
        alive = [z.kind for z in self.world.zombies if z.alive]
        kinds = [k for k, lvl in UNLOCK.items() if lvl <= self.level]
        weights = []
        for i, kind in enumerate(kinds):
            since = self.progress - i / len(kinds)          # how long ago this kind joined
            joined = since >= 0 and not (kind == "bomber" and alive.count(kind) >= BOMBER_ARCADE_MAX)
            weights.append(WEIGHT[kind] * max(0.2, 1.0 - since) if joined else 0.0)
        return random.choices(kinds, weights)[0]

    def spawn_group(self):
        lvl, tunnel, done = self.level, self.world.tunnel, self.progress
        slow, fast = self.GAP_RAMP
        self.spawn_timer = (max(self.GAP_MIN, 2.4 - 0.12 * lvl) * (slow + (fast - slow) * done)
                            * random.uniform(0.6, 1.4))
        kind, route = self.pick_kind(), self.next_route()
        armor = random.random() < self.composer.armor_chance_at(lvl) * min(1.0, 1.5 * done)
        count = 3 if kind == "fast" and random.random() < 0.35 else 1       # runners come in packs
        if tunnel and tunnel.state == "open" and random.random() < 0.15:
            route = self.world.map.tunnel_route
            count = max(count, random.randint(2, 3))
            tunnel.puff()
        count = min(count, self.left)
        for _ in range(count):
            self.world.spawn_zombie(kind, route, self.hp_mult(), armor)
        self.left -= count
        if not self.halfway and self.progress >= 0.5:
            self.halfway = True
            if (tunnel and tunnel.state == "sealed"         # never as a wave starts or in a break
                    and lvl >= self.world.mapdef.tunnel["arcade_level"]):
                tunnel.schedule(0.0)
        if (not self.boss_sent and self.number % self.BOSS_EVERY == 0
                and self.progress >= self.BOSS_AT):
            self.boss_sent = True
            self.spawn_boss()


world_module.ArcadeDirector = WaveDirector
