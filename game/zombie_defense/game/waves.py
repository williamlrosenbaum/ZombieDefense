"""Wave planning and pacing: build phase -> wave -> reward -> build phase ...

Every map ramps from an easy first wave up to its own peak. Internally a wave
is converted to a "level" on a 1-15 scale (Meadow's 7 waves climb to level 10,
Forest's 10 waves to 13, Wasteland's 15 waves to 15); new zombie types, wave
size, armor and toughness all follow that level.
"""
import random

# level at which each zombie type first appears
UNLOCK = {"basic": 1, "ranged": 3, "crawler": 4, "fast": 5, "bomber": 5, "bloater": 6, "beefy": 7,
          "riot": 9}
COST = {"basic": 1.0, "ranged": 1.4, "crawler": 1.3, "fast": 1.3, "bomber": 2.0, "bloater": 2.5,
        "beefy": 4.0, "riot": 3.5}
# random mix of each wave. Bombers are not drawn at random in the campaign: each wave
# gets a set number of them (see bomber_count); this weight is only used in arcade.
WEIGHT = {"basic": 10, "ranged": 4, "crawler": 4, "fast": 5, "bomber": 1.0, "bloater": 2.5,
          "beefy": 2, "riot": 2}
BOMBER_ARCADE_MAX = 3       # bombers alive at once in arcade
BOSSES = ("boss", "queen")
TUNNEL = -1                 # route index meaning "comes out of the tunnel"


class WaveComposer:
    """Turns a wave number into a spawn list of (delay, kind, armored, route_index)."""

    def __init__(self, mapdef, routes):
        self.mapdef = mapdef
        self.routes = routes

    def level(self, wave):
        """Map a wave number onto the 1..peak difficulty scale."""
        total = self.mapdef.waves
        if total <= 1:
            return float(self.mapdef.peak)
        return 1.0 + (wave - 1) * (self.mapdef.peak - 1) / (total - 1)

    def unlocked(self, wave):
        lvl = self.level(wave)
        return [k for k, w in UNLOCK.items() if w <= lvl + 1e-6]

    def debut(self, wave):
        if wave <= 1:
            return []
        before = set(self.unlocked(wave - 1))
        return [k for k in self.unlocked(wave) if k not in before]

    def armor_chance(self, wave):
        return self.armor_chance_at(self.level(wave))

    def armor_chance_at(self, level):
        return min(0.55, max(0.0, 0.05 * (level - 4)) + self.mapdef.armor_bonus)

    def bosses(self, wave):
        return list(self.mapdef.bosses.get(wave, []))

    def compose(self, wave, rng=random):
        lvl = self.level(wave)
        d = self.mapdef
        progress = (wave - 1) / max(1, d.waves - 1)
        size = d.budget_mult + (d.budget_late - d.budget_mult) * progress   # waves grow late
        budget = (8 + 4.5 * lvl + 0.3 * lvl * lvl) * size
        bosses = self.bosses(wave)
        budget *= (0.7, 0.7, 0.55)[min(2, len(bosses))] if bosses else 1.0
        kinds = [k for k in self.unlocked(wave) if k != "bomber"]
        bombers = self.bomber_count(wave)
        budget -= COST["bomber"] * bombers
        picks = []
        for k in self.debut(wave):              # introduce new zombies properly
            if k == "bomber":
                continue
            picks += [k] * 3
            budget -= COST[k] * 3
        weights = [WEIGHT[k] for k in kinds]
        while budget > 0:
            k = rng.choices(kinds, weights)[0]
            picks.append(k)
            budget -= COST[k]
        rng.shuffle(picks)
        for b in range(bombers):                # bombers spread through the wave
            picks.insert(len(picks) * (b + 1) // (bombers + 1), "bomber")
        # close to the old pace early on, much faster spawns in the late waves
        interval = max(0.3, 1.25 - 0.065 * lvl)
        armor = self.armor_chance(wave)
        plan = []
        for i, k in enumerate(picks):
            delay = interval * rng.uniform(0.6, 1.4)
            if k == "fast" and rng.random() < 0.4:
                delay *= 0.3                     # runners arrive in packs
            plan.append([delay, k, rng.random() < armor, i % len(self.routes)])
        # once the tunnel is open, small groups also crawl out of it during the wave
        groups = self.tunnel_groups(wave)
        for g in range(groups):
            at = len(plan) * (g + 1) // (groups + 1)
            size = rng.randint(2, 4)
            group = [[interval if n == 0 else 0.4, rng.choices(kinds, weights)[0],
                      rng.random() < armor, TUNNEL] for n in range(size)]
            plan[at:at] = group
        # bosses walk in part-way through the wave, the second one a little later
        for n, kind in enumerate(bosses):
            at = len(plan) * (2 + n) // 5
            plan.insert(at, [2.0, kind, False, (n + rng.randrange(2)) % len(self.routes)])
        if plan:
            plan[0][0] = 1.0
        return plan

    def bomber_count(self, wave):
        """A set number of bombers per wave: 2 once they appear, 3 from halfway
        through the map, 4 on the last wave."""
        if "bomber" not in self.unlocked(wave):
            return 0
        progress = (wave - 1) / max(1, self.mapdef.waves - 1)
        return self.BOMBERS_BASE + int(self.BOMBERS_GROW * progress)

    BOMBERS_BASE = 2
    BOMBERS_GROW = 2

    def tunnel_groups(self, wave):
        """How many groups come out of the tunnel this wave (0 while it is sealed)."""
        tunnel = self.mapdef.tunnel
        if not tunnel or wave < tunnel["opens"]:
            return 0
        return min(4, 2 + (wave - tunnel["opens"]) // 2)

    def hp_mult(self, wave, kind=None):
        if kind in BOSSES:
            return self.mapdef.boss_mult          # boss health is fixed per map
        return self.mapdef.hp_mult * (1.0 + self.mapdef.hp_growth * (self.level(wave) - 1))


class WaveManager:
    FIRST_BUILD = 30.0
    BUILD = 20.0

    def __init__(self, world, start_wave=1):
        self.world = world
        self.composer = WaveComposer(world.mapdef, world.map.routes)
        self.wave = start_wave
        self.state = "build"
        self.timer = self.FIRST_BUILD if start_wave == 1 else self.BUILD
        self.queue = []
        self.spawn_timer = 0.0
        self.total = 0
        self.spawned = 0
        self.boss_wave = False

    @property
    def remaining(self):
        return len(self.queue) + sum(1 for z in self.world.zombies if z.alive)

    def skip_build(self):
        if self.state == "build":
            self.timer = 0.0

    def intensity(self):
        """Difficulty on the 1-15 scale (the music follows it)."""
        return self.composer.level(self.wave)

    def start_wave(self):
        self.queue = self.composer.compose(self.wave)
        self.total = len(self.queue)
        self.spawned = 0
        self.spawn_timer = 0.0
        self.boss_wave = any(k in BOSSES for _d, k, _a, _r in self.queue)
        self.state = "active"
        self.world.events.append(("wave_start", self.wave))

    def update(self, dt):
        if self.state == "build":
            self.timer -= dt
            if self.timer <= 0:
                self.start_wave()
        elif self.state == "active":
            self.spawn_timer -= dt
            while self.queue and self.spawn_timer <= 0:
                delay, kind, armored, route_i = self.queue.pop(0)
                self.spawn_timer += delay
                tunnel = self.world.tunnel
                if route_i == TUNNEL and tunnel is not None:
                    route = self.world.map.tunnel_route
                    tunnel.puff()
                else:
                    route = self.world.map.routes[max(0, route_i)]
                self.world.spawn_zombie(kind, route, self.composer.hp_mult(self.wave, kind), armored)
                self.spawned += 1
                if kind in BOSSES:
                    self.world.events.append(("boss", kind))
            if not self.queue and not any(z.alive for z in self.world.zombies):
                self.finish_wave()

    def finish_wave(self):
        reward = 40 + 10 * self.wave
        self.world.add_coins(reward)
        self.world.events.append(("wave_clear", (self.wave, reward)))
        if self.wave >= self.world.mapdef.waves:
            self.state = "done"
            self.world.events.append(("victory", None))
            return
        self.wave += 1
        self.state = "build"
        self.timer = self.BUILD
        self.world.events.append(("build_phase", self.wave))
        tunnel = self.world.tunnel
        if tunnel and self.wave >= self.world.mapdef.tunnel["opens"] and tunnel.state == "sealed":
            tunnel.schedule(2.8)            # after the "wave cleared" banner


# XP for each kind of zombie in arcade mode (tougher zombies are worth more)
XP = {"basic": 10, "fast": 15, "crawler": 15, "ranged": 20, "bomber": 35, "bloater": 30, "beefy": 50,
      "riot": 60, "alpha": 20, "boss": 500, "queen": 750}


class ArcadeDirector:
    """Arcade mode: no waves. Zombies keep coming and a hidden difficulty level climbs
    every LEVEL_TIME seconds, so spawns get faster, tougher and more varied. A boss
    arrives every BOSS_TIME seconds; from the third one on, both bosses come together.
    The player never sees the level or a timer - only their XP, which is the score.

    The pressure comes in hidden cycles, like waves you can't see: a push of
    PUSH_TIME seconds that builds up to a peak, then a breather where zombies
    only trickle in. The breather adapts to how you are doing: it lasts at least
    LULL_MIN seconds and ends once you have thinned the map out - down to
    LULL_THIN of the zombies that were alive when it began, or LULL_CLEAR,
    whichever is more - or after LULL_MAX seconds at most. (Zombies spend a long
    time walking the road, so "every zombie dead" would almost never happen.) Doing well means
    the next push comes quickly; swamped, you get time to dig out first.
    Bosses wait for the next push. On top of that, a pile-up limiter slows
    spawns whenever the map gets crowded (see CROWD_START).

    It offers the same interface the HUD and music read from WaveManager.
    """

    PREP = 30.0                 # build time before the first zombie
    LEVEL_TIME = 40.0
    BOSS_TIME = 180.0
    MAX_ALIVE = 110             # keeps the frame rate smooth late in a run
    PUSH_TIME = 33.0            # spawns build from a bit slower to a bit faster than normal
    PUSH_RAMP = (1.15, 0.85)    # spawn-gap multiplier at the start / end of a push
    LULL_MIN = 10.0             # the breather always lasts this long ...
    LULL_MAX = 30.0             # ... and never longer than this
    LULL_CLEAR = 4              # it ends early once this few zombies are left ...
    LULL_THIN = 0.5             # ... or half as many as when it began
    LULL_GAP = 6.0              # spawn-gap multiplier during a breather (about a sixth)
    # pile-up limiter: past CROWD_START zombies on the map, spawns slow down - one
    # extra spawn gap for every CROWD_SPAN zombies more (twice the gap at 30, three
    # times at 40), so the map fills to a hard-but-fightable level instead of snowballing
    CROWD_START = 20
    CROWD_SPAN = 10.0

    def __init__(self, world):
        self.world = world
        self.composer = WaveComposer(world.mapdef, world.map.routes)
        self.state = "build"
        self.timer = self.PREP
        self.elapsed = 0.0          # seconds since the zombies started
        self.spawn_timer = 1.0
        self.boss_timer = self.BOSS_TIME
        self.bosses_sent = 0
        self.boss_wave = False
        self.route_i = 0
        self.phase = "push"         # hidden pacing: "push" or "lull"
        self.phase_t = 0.0
        self.lull_target = 0
        self.lulls = []             # how long each breather lasted (for testing)

    # ------------------------------------------------------------ HUD / music interface
    @property
    def level(self):
        return 1 + int(self.elapsed // self.LEVEL_TIME)

    @property
    def wave(self):
        return self.level

    @property
    def remaining(self):
        return sum(1 for z in self.world.zombies if z.alive)

    def intensity(self):
        return min(15.0, float(self.level))

    def skip_build(self):
        if self.state == "build":
            self.timer = 0.0

    # ------------------------------------------------------------ hidden pacing
    @property
    def in_lull(self):
        return self.phase == "lull"

    def update_pacing(self, dt):
        self.phase_t += dt
        if self.phase == "push":
            if self.phase_t >= self.PUSH_TIME:
                self.phase, self.phase_t = "lull", 0.0
                self.lull_target = max(self.LULL_CLEAR, int(self.remaining * self.LULL_THIN))
        elif self.phase_t >= self.LULL_MIN and (self.remaining <= self.lull_target
                                                or self.phase_t >= self.LULL_MAX):
            self.lulls.append(self.phase_t)
            self.phase, self.phase_t = "push", 0.0
            self.spawn_timer = min(self.spawn_timer, 0.5)   # the next push starts promptly

    def gap_mult(self):
        """How much longer than normal the gap between spawns is right now."""
        crowd = 1.0 + max(0, self.remaining - self.CROWD_START) / self.CROWD_SPAN
        if self.in_lull:
            return self.LULL_GAP * crowd
        start, end = self.PUSH_RAMP
        return (start + (end - start) * min(1.0, self.phase_t / self.PUSH_TIME)) * crowd

    # ------------------------------------------------------------ spawning
    def hp_mult(self):
        return self.world.mapdef.hp_mult * (1.0 + 0.08 * (self.level - 1))

    def pick_kind(self):
        kinds = [k for k, lvl in UNLOCK.items() if lvl <= self.level]
        bombers = sum(1 for z in self.world.zombies if z.alive and z.kind == "bomber")
        if bombers >= BOMBER_ARCADE_MAX and "bomber" in kinds:
            kinds.remove("bomber")
        return random.choices(kinds, [WEIGHT[k] for k in kinds])[0]

    def next_route(self):
        self.route_i = (self.route_i + 1) % len(self.world.map.routes)
        return self.world.map.routes[self.route_i]

    def spawn_boss(self):
        self.bosses_sent += 1
        n = self.bosses_sent
        kinds = ["boss"] if n % 2 == 1 else ["queen"]
        if n >= 3:
            kinds = ["boss", "queen"]
        mult = self.world.mapdef.boss_mult * (1.0 + 0.25 * (n - 1))
        for kind in kinds:
            self.world.spawn_zombie(kind, self.next_route(), mult, n >= 4)
            self.world.events.append(("boss", kind))

    def update(self, dt):
        if self.state == "build":
            self.timer -= dt
            if self.timer <= 0:
                self.state = "active"
                self.world.events.append(("arcade_start", None))
            return
        self.elapsed += dt
        tunnel = self.world.tunnel
        if (tunnel and tunnel.state == "sealed"
                and self.level >= self.world.mapdef.tunnel["arcade_level"]):
            tunnel.schedule(0.0)
        self.boss_timer -= dt
        if self.boss_timer <= 0 and not self.in_lull:     # never during a breather
            self.boss_timer = self.BOSS_TIME
            self.spawn_boss()
        self.spawn_timer -= dt
        self.update_pacing(dt)
        if self.spawn_timer <= 0:
            lvl = self.level
            lull = self.in_lull
            self.spawn_timer = (max(0.28, 2.4 - 0.12 * lvl) * self.gap_mult()
                                * random.uniform(0.6, 1.4))
            if self.remaining < self.MAX_ALIVE:
                kind = self.pick_kind()
                armor = random.random() < self.composer.armor_chance_at(lvl)
                # runner packs and tunnel groups only come during a push
                count = 3 if kind == "fast" and not lull and random.random() < 0.35 else 1
                route = self.next_route()
                if tunnel and tunnel.state == "open" and not lull and random.random() < 0.15:
                    route = self.world.map.tunnel_route      # a small group from the tunnel
                    count = max(count, random.randint(2, 3))
                    tunnel.puff()
                for _ in range(count):
                    self.world.spawn_zombie(kind, route, self.hp_mult(), armor)
