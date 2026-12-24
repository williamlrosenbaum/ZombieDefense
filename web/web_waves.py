"""The demo's hidden waves. Each one opens with walkers and works up to the hardest zombies, and
the next starts while the last few are still being fought: its easy opening is the player's
breathing room, so the map is never empty.

Once every zombie type is out, the endgame starts: each wave gets a theme, some zombies are
mutants, bosses come more often, and all of them hit harder and (runners aside) get faster.

The game never announces any of it. Importing this file switches it on; the desktop game keeps
the pacing in ArcadeDirector."""
import math
import random

from zombie_defense.game import world as world_module
from zombie_defense.game.waves import BOMBER_ARCADE_MAX, UNLOCK, WEIGHT, ArcadeDirector
from zombie_defense.game.zombies import Zombie

# endgame wave themes. "more" multiplies how often a kind comes; the rest have defaults in Theme
THEMES = {
    "horde": dict(more={"basic": 3, "crawler": 3}, size=1.3, gap=0.7),
    "siege": dict(more={"riot": 8, "beefy": 6}, size=0.75, armor=0.3),
    "demolition": dict(more={"bomber": 8, "bloater": 5}, size=0.9, bombers=6),
    "acid": dict(more={"ranged": 7, "bloater": 3}),
}


class Theme:
    def __init__(self, more=None, size=1.0, gap=1.0, armor=0.0, bombers=BOMBER_ARCADE_MAX):
        self.more, self.size, self.gap = more or {}, size, gap
        self.armor, self.bombers = armor, bombers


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
    # riots shrug off most fire, so they never come close together, wherever they come from
    RIOT_GAP = 4.0              # seconds between one riot and the next
    LONERS = ("riot", "beefy")  # these climb out of the tunnel one at a time, not in groups
    # the endgame, from the first wave after every type is out. `rank` counts its waves: 1, 2, 3 ...
    ENDGAME = 6
    BOSS_EVERY_LATE = 2
    HEALTH = 1.15               # health multiplies by this every rank, bosses included
    MUTANTS = (0.08, 0.45)      # share of zombies that are mutants: per rank, at most
    SPEED = (0.04, 0.4)         # how much faster every zombie is: per rank, at most
    DAMAGE = (0.1, 1.5)         # how much harder they hit you and the camp: per rank, at most
    # runners are the hardest to hit, so the demo goes easy with them: they come later and less
    # often than in the desktop game, are a bit slower, never speed up and are never mutants
    RUNNER = "fast"
    RUNNER_WAVE = 4             # the first wave with runners
    RUNNER_SHARE = 0.5          # how often they come, next to the desktop game
    RUNNER_SPEED = 0.85         # how fast they run, next to the desktop game
    PACKS = 0.35                # how often a runner brings two more along. Alone until the endgame
    MUTANT_HP, MUTANT_SPEED, MUTANT_DAMAGE, MUTANT_WORTH = 2.0, 1.25, 1.5, 2

    def __init__(self, world):
        super().__init__(world)
        self.number = 0
        self.theme_name = None
        self.last_riot = -self.RIOT_GAP
        self.themes = []                # the ones still to come before any repeats
        self.start_wave()

    def start_wave(self):
        self.number += 1
        self.rank = max(0, self.number - self.ENDGAME + 1)
        if self.rank:
            if not self.themes:         # every theme once, in a new order each time round
                self.themes = random.sample(list(THEMES), len(THEMES))
                if self.themes[-1] == self.theme_name:          # not twice in a row
                    self.themes.reverse()
            self.theme_name = self.themes.pop()
        self.theme = Theme(**THEMES.get(self.theme_name, {}))
        size = min(self.SIZE_MAX, self.SIZE_FIRST + self.SIZE_STEP * (self.number - 1))
        self.size = int(size * self.theme.size)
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

    @property
    def boss_due(self):
        if self.number > self.ENDGAME:
            return (self.number - self.ENDGAME) % self.BOSS_EVERY_LATE == 0
        return self.number % self.BOSS_EVERY == 0

    def ramp(self, per_rank_and_most):
        per_rank, most = per_rank_and_most
        return min(most, per_rank * self.rank)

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
        return mult * self.theme.gap

    def pick_kind(self):
        """Walkers open the wave. The tougher kinds join one by one, in the order the game
        unlocks them, and the easy ones thin out as they do. A theme's own kinds all join as
        soon as the easy opening is over."""
        bombers = sum(1 for z in self.world.zombies if z.alive and z.kind == "bomber")
        kinds = [k for k, lvl in UNLOCK.items() if lvl <= self.level
                 and (k != self.RUNNER or self.number >= self.RUNNER_WAVE)]
        weights = []
        for i, kind in enumerate(kinds):
            joins = self.EASY + (1.0 - self.EASY) * (i - 1) / len(kinds) if i else 0.0
            more = self.theme.more.get(kind, 1.0)
            if more > 1.0:
                joins = min(joins, self.EASY)
            since = self.progress - joins
            ready = since >= 0 and not (kind == "bomber" and bombers >= self.theme.bombers
                                        or kind == "riot"
                                        and self.elapsed - self.last_riot < self.RIOT_GAP)
            share = self.RUNNER_SHARE if kind == self.RUNNER else 1.0
            weights.append(WEIGHT[kind] * share * more * max(0.2, 1.0 - since) if ready else 0.0)
        return random.choices(kinds, weights)[0]

    def spawn_one(self, kind, route, armor):
        # no mutants in the easy opening
        mutant = (kind != self.RUNNER and self.progress >= self.EASY
                  and random.random() < self.ramp(self.MUTANTS))
        hp = self.hp_mult() * self.HEALTH ** self.rank * (self.MUTANT_HP if mutant else 1.0)
        z = self.world.spawn_zombie(kind, route, hp, armor)
        self.strengthen(z)
        if mutant:
            z.speed *= self.MUTANT_SPEED
            z.damage *= self.MUTANT_DAMAGE
            z.camp_dps *= self.MUTANT_DAMAGE
            z.coins = tuple(c * self.MUTANT_WORTH for c in z.coins)
            z.xp_mult = self.MUTANT_WORTH
            z.glow = self.world.new_item("oval", "decal", outline="#ff3030", width=3)

    def strengthen(self, z):
        """The endgame's extra speed and damage."""
        harder = 1.0 + self.ramp(self.DAMAGE)
        if z.kind != self.RUNNER:
            z.speed *= 1.0 + self.ramp(self.SPEED)
        z.damage *= harder
        z.camp_dps *= harder

    def spawn_boss(self):
        before = len(self.world.zombies)
        super().spawn_boss()
        for z in self.world.zombies[before:]:
            z.max_hp *= self.HEALTH ** self.rank
            z.hp = z.max_hp
            if z.armored:
                z.armor_max = z.armor_hp = z.max_hp * 0.6
            self.strengthen(z)

    def spawn_group(self):
        lvl, tunnel = self.level, self.world.tunnel
        self.spawn_timer = (max(self.GAP_MIN, 2.4 - 0.12 * lvl) * self.gap_mult()
                            * random.uniform(0.6, 1.4))
        kind, route = self.pick_kind(), self.next_route()
        armor_chance = self.composer.armor_chance_at(lvl) + self.theme.armor
        armor = random.random() < armor_chance * min(1.0, 1.5 * self.progress)
        pack = kind == self.RUNNER and self.rank and random.random() < self.PACKS
        count = 3 if pack else 1
        if tunnel and tunnel.state == "open" and random.random() < 0.15:
            route = self.world.map.tunnel_route
            if kind not in self.LONERS and (kind != self.RUNNER or self.rank):
                count = max(count, random.randint(2, 3))
            tunnel.puff()
        if kind == "riot":
            self.last_riot = self.elapsed
        count = min(count, self.left)
        for _ in range(count):
            self.spawn_one(kind, route, armor)
        self.left -= count
        if not self.halfway and self.progress >= 0.5:
            self.halfway = True
            if (tunnel and tunnel.state == "sealed"         # never as a wave starts
                    and lvl >= self.world.mapdef.tunnel["arcade_level"]):
                tunnel.schedule(0.0)
        if (not self.boss_sent and self.boss_due
                and self.progress >= self.BOSS_AT):
            self.boss_sent = True
            self.spawn_boss()


_spawn = world_module.World.spawn_zombie


def spawn_zombie(self, kind, *args, **kwargs):
    """Bosses call up runners too: those keep to the same rules."""
    if kind == WaveDirector.RUNNER and self.waves.number < WaveDirector.RUNNER_WAVE:
        kind = "basic"
    z = _spawn(self, kind, *args, **kwargs)
    if kind == WaveDirector.RUNNER:
        z.speed *= WaveDirector.RUNNER_SPEED
    return z


world_module.World.spawn_zombie = spawn_zombie

_render, _remove = Zombie.render, Zombie.remove


def render(self):
    """Mutants stand in a pulsing red ring."""
    _render(self)
    glow = getattr(self, "glow", None)
    if glow and self.alive:
        r = self.radius + 5 + math.sin(self.anim * 6) * 2
        x, y = self.x + self.world.ox, self.y + self.world.oy
        self.world.canvas.coords(glow, x - r, y - r, x + r, y + r)


def remove(self):
    _remove(self)
    if getattr(self, "glow", None):
        self.world.canvas.delete(self.glow)
        self.glow = None


Zombie.render, Zombie.remove = render, remove
world_module.ArcadeDirector = WaveDirector
