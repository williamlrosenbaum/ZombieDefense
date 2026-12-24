"""The demo's hidden waves. Each one opens with walkers and works up to the hardest zombies, and
the next starts while the last few are still being fought: its easy opening is the player's
breathing room, so the map is never empty. The game never mentions any of it. Importing this
file switches it on; the desktop game keeps the pacing in ArcadeDirector."""
import random

from zombie_defense.game import world as world_module
from zombie_defense.game.waves import BOMBER_ARCADE_MAX, UNLOCK, WEIGHT, ArcadeDirector


class WaveDirector(ArcadeDirector):
    SIZE_FIRST = 30             # zombies in the first wave ...
    SIZE_STEP = 10              # ... how many more in each one after it ...
    SIZE_MAX = 140              # ... and the most there can be
    LEVELS_PER_WAVE = 2
    EASY = 0.25                 # this much of each wave is walkers only
    GAP_MIN = 0.55              # base seconds between spawns, at the very fastest
    GAP_RAMP = (1.25, 0.75)     # spawn-gap multiplier at the start / end of a wave
    BOSS_EVERY = 3              # waves
    BOSS_AT = 0.75              # how far into the wave the boss comes
    # the next wave starts once this share of the last one is alive, but never while more
    # than NEXT_MAX are - or NEXT_WAIT seconds after the last spawn, whatever is left
    NEXT_AT = 0.25
    NEXT_MAX = 15
    NEXT_WAIT = 45.0

    def __init__(self, world):
        super().__init__(world)
        self.number = 0
        self.start_wave()

    def start_wave(self):
        self.number += 1
        self.size = min(self.SIZE_MAX, self.SIZE_FIRST + self.SIZE_STEP * (self.number - 1))
        self.left = self.size           # still to spawn
        self.since_spawn = 0.0
        self.halfway = self.boss_sent = False
        self.spawn_timer = 1.0

    @property
    def level(self):
        return 1 + self.LEVELS_PER_WAVE * (self.number - 1)

    @property
    def progress(self):
        """How much of the wave has spawned, 0 to 1."""
        return 1.0 - self.left / self.size

    def intensity(self):
        """The music steps up halfway through a wave, so it never gives away the start of one."""
        behind = 0 if self.halfway else self.LEVELS_PER_WAVE
        return min(15.0, max(1.0, float(self.level - behind)))

    def update(self, dt):
        if self.state == "build":
            super().update(dt)          # the build time before the first zombie
            return
        self.elapsed += dt
        self.since_spawn += dt
        if self.left > 0:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0 and self.remaining < self.MAX_ALIVE:
                self.spawn_group()
                self.since_spawn = 0.0
        elif (self.remaining <= min(self.NEXT_MAX, self.size * self.NEXT_AT)
              or self.since_spawn >= self.NEXT_WAIT):
            self.start_wave()

    def gap_mult(self):
        slow, fast = self.GAP_RAMP
        mult = slow + (fast - slow) * self.progress
        if not self.halfway:            # a player who has fallen behind gets time to dig out
            mult *= 1.0 + max(0, self.remaining - self.CROWD_START) / self.CROWD_SPAN
        return mult

    def pick_kind(self):
        """Walkers open the wave. The tougher kinds join one by one, in the order the game
        unlocks them, and the easy ones thin out as they do."""
        bombers = sum(1 for z in self.world.zombies if z.alive and z.kind == "bomber")
        kinds = [k for k, lvl in UNLOCK.items() if lvl <= self.level]
        weights = []
        for i, kind in enumerate(kinds):
            joins = self.EASY + (1.0 - self.EASY) * (i - 1) / len(kinds) if i else 0.0
            since = self.progress - joins
            ready = since >= 0 and not (kind == "bomber" and bombers >= BOMBER_ARCADE_MAX)
            weights.append(WEIGHT[kind] * max(0.2, 1.0 - since) if ready else 0.0)
        return random.choices(kinds, weights)[0]

    def spawn_group(self):
        lvl, tunnel = self.level, self.world.tunnel
        self.spawn_timer = (max(self.GAP_MIN, 2.4 - 0.12 * lvl) * self.gap_mult()
                            * random.uniform(0.6, 1.4))
        kind, route = self.pick_kind(), self.next_route()
        armor = random.random() < self.composer.armor_chance_at(lvl) * min(1.0, 1.5 * self.progress)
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
            if (tunnel and tunnel.state == "sealed"         # never as a wave starts
                    and lvl >= self.world.mapdef.tunnel["arcade_level"]):
                tunnel.schedule(0.0)
        if (not self.boss_sent and self.number % self.BOSS_EVERY == 0
                and self.progress >= self.BOSS_AT):
            self.boss_sent = True
            self.spawn_boss()


world_module.ArcadeDirector = WaveDirector
