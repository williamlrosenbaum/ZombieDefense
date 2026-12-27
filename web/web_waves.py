"""The demo's hidden waves. Each one opens with walkers and works up to the hardest zombies, and
the next starts while the last few are still being fought: its easy opening is the player's
breathing room, so the map is never empty.

Once every zombie type is out, the endgame starts: each wave gets a theme, alphas join in,
bosses come more often, and all of them hit harder and (runners and alphas aside) speed up.

The game never announces any of it. Importing this file switches it on; the desktop game keeps
the pacing in ArcadeDirector."""
import random

from zombie_defense.content.maps import MAPS
from zombie_defense.game import world as world_module
from zombie_defense.game.waves import BOMBER_ARCADE_MAX, UNLOCK, WEIGHT, ArcadeDirector

# the Forest and the Wasteland on top of the demo's own late game were too much: less health there
MAPS[1].boss_mult = 1.15
MAPS[2].hp_mult, MAPS[2].boss_mult = 1.5, 1.3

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
    SIZE_FIRST = 44             # zombies in the first wave ...
    SIZE_STEP = 10              # ... how many more in each one after it ...
    SIZE_MAX = 110              # ... and the most there can be
    LEVELS_PER_WAVE = 2
    EASY = 0.25                 # this much of each wave is walkers only
    GAP = (1.15, 0.02)          # base seconds between spawns, and how much faster per level ...
    GAP_TOUGH = (2.4, 0.12)     # the same on maps where every zombie has extra health: a gentler start
    GAP_MIN = 0.9               # ... down to this
    GAP_RAMP = (1.25, 0.75)     # spawn-gap multiplier at the start / end of a wave
    BOSS_EVERY = 3              # waves
    BOSS_AT = 0.75              # how far into the wave the boss comes
    BOSSES_MAX = 3              # in one wave. The late ones bring two, then one more every 2 waves
    BOSSES_LATE = 9             # the first wave that brings two; from then on every wave has bosses
    BOSSES_AT = (0.3, 0.9)      # how far into the wave the first and the last of several come
    BOSS_HEALTH = (1.2, 0.2)    # boss health in the first boss wave, and how much of it each later
                                # wave adds
    HARD_WAVE = 7               # the first wave with hardened zombies (web_hardened.py) ...
    HARD = (0.1, 0.6)           # ... and their share: what each wave adds, and the most there can be
    HARD_NEVER = ("bomber",)
    # the next wave starts once this share of the last one is alive, but never while more
    # than NEXT_MAX are - or NEXT_WAIT seconds after the last spawn, whatever is left
    NEXT_AT = 0.25
    NEXT_MAX = 15
    NEXT_WAIT = 45.0
    # riots shrug off most fire, so they never come close together, wherever they come from
    RIOT_GAP = 4.0              # seconds between one riot and the next
    LONERS = ("riot", "beefy")  # these climb out of the tunnel one at a time, not in groups
    # only so many zombies with a lot of health at once, or they pile up faster than anyone can
    # shoot them. While the map is full of them, runners and walkers come instead
    HEAVY = ("alpha", "bloater", "beefy", "riot")
    HEAVY_MAX = (4, 8)          # alive at once: before the endgame, at most (one more every 2 ranks)
    FILL_RUNNERS = 0.15         # this share of the stand-ins are runners, the rest are walkers ...
    FILL_ARMOR = 0.5            # ... and at least this share of those walkers wear armor
    # the endgame, from the first wave after every type is out. `rank` counts its waves: 1, 2, 3 ...
    ENDGAME = 6
    HEALTH = 1.08               # health multiplies by this every rank, bosses included
    ALPHAS = (0.02, 0.12)       # share of zombies that are alphas: per rank, at most
    SPEED = (0.015, 0.12)       # how much faster every zombie is: per rank, at most
    DAMAGE = (0.06, 0.8)        # how much harder they hit you and the camp: per rank, at most
    # runners are the hardest to hit, so the demo goes easy with them: they come later and less
    # often than in the desktop game, are a bit slower and never speed up
    RUNNER = "fast"
    RUNNER_WAVE = 3             # the first wave with runners
    RUNNER_SHARE = 0.75         # how often they come, next to the desktop game
    RUNNER_SPEED = 0.85         # how fast they run, next to the desktop game
    PACKS = 0.35                # how often a runner brings two more along. Alone until the endgame
    STEADY = (RUNNER, "alpha")  # these are fast enough as they are: the endgame doesn't speed them up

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
        self.halfway = False
        self.bosses_at = self.plan_bosses()
        if self.number == self.HARD_WAVE:
            self.world.events.append(("hardened", None))
        self.spawn_timer = 1.0

    @property
    def level(self):
        return 1 + self.LEVELS_PER_WAVE * (self.number - 1)

    @property
    def progress(self):
        """How much of the wave has spawned, 0 to 1."""
        return 1.0 - self.left / self.size

    def plan_bosses(self):
        """-> how far into this wave each of its bosses comes."""
        if self.number < self.BOSSES_LATE:
            return [self.BOSS_AT] if self.number % self.BOSS_EVERY == 0 else []
        n = min(self.BOSSES_MAX, 2 + (self.number - self.BOSSES_LATE) // 2)
        first, last = self.BOSSES_AT
        return [first + (last - first) * i / (n - 1) for i in range(n)]

    @property
    def hard_share(self):
        per_wave, most = self.HARD
        return min(most, per_wave * max(0, self.number - self.HARD_WAVE + 1))

    @property
    def heavies(self):
        return sum(1 for z in self.world.zombies if z.alive and z.kind in self.HEAVY)

    @property
    def heavy_max(self):
        first, most = self.HEAVY_MAX
        return min(most, first + self.rank // 2)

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
        soon as the easy opening is over, and so do the endgame's alphas."""
        if self.progress >= self.EASY and random.random() < self.ramp(self.ALPHAS):
            return "alpha"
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
        z = self.world.spawn_zombie(kind, route, self.hp_mult() * self.HEALTH ** self.rank, armor)
        self.strengthen(z)
        z.hardened = kind not in self.HARD_NEVER and random.random() < self.hard_share

    def strengthen(self, z):
        """The endgame's extra speed and damage."""
        harder = 1.0 + self.ramp(self.DAMAGE)
        if z.kind not in self.STEADY:
            z.speed *= 1.0 + self.ramp(self.SPEED)
        z.damage *= harder
        z.camp_dps *= harder

    def spawn_boss(self):
        """The two kinds take turns."""
        kind = "queen" if self.bosses_sent % 2 else "boss"
        self.bosses_sent += 1
        first, more = self.BOSS_HEALTH
        mult = (self.world.mapdef.boss_mult * first * (1.0 + more * (self.number - self.BOSS_EVERY))
                * self.HEALTH ** self.rank)
        self.strengthen(self.world.spawn_zombie(kind, self.next_route(), mult))
        self.world.events.append(("boss", kind))

    def spawn_group(self):
        lvl, tunnel = self.level, self.world.tunnel
        first, faster = self.GAP_TOUGH if self.world.mapdef.hp_mult > 1 else self.GAP
        self.spawn_timer = (max(self.GAP_MIN, first - faster * lvl) * self.gap_mult()
                            * random.uniform(0.6, 1.4))
        kind, route = self.pick_kind(), self.next_route()
        armor_chance = self.composer.armor_chance_at(lvl) + self.theme.armor
        armor = random.random() < armor_chance * min(1.0, 1.5 * self.progress)
        if kind in self.HEAVY and self.heavies >= self.heavy_max:
            kind = self.RUNNER if random.random() < self.FILL_RUNNERS else "basic"
            armor = armor or kind == "basic" and random.random() < self.FILL_ARMOR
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
        if self.bosses_at and self.progress >= self.bosses_at[0]:
            self.bosses_at.pop(0)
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
world_module.ArcadeDirector = WaveDirector
