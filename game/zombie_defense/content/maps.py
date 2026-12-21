"""Map definitions. Coordinates are in tiles on a 32 x 24 grid.

paths:  each path is a list of waypoints joined by straight horizontal or
        vertical runs. The first point sits just off-screen (spawn), the last
        one is where zombies reach the camp.
spots:  defense spots as (col, row, facing) - the spot sits on grass beside the
        path and faces the path tile its traps cover ("r", "l", "u", "d").
walls:  cover walls as (col, row, "h" or "v", length in tiles). Nothing passes them.
camp:   centre of the camp in tiles.
waves:  how many waves clear the map.
peak:   how hard the final wave is, on a 1-15 scale (waves ramp up to it).
bosses: {wave: [boss kinds]} - "boss" is the Abomination, "queen" the Brood Queen.
tunnel: an optional zombie tunnel. "trail" runs from the tunnel mouth (first point)
        to a tile on the road (last point). It stays sealed until wave "opens"
        (or difficulty level "arcade_level" in arcade mode), then breaks open and
        small groups of zombies crawl out of it every wave.
"""


class MapDef:
    def __init__(self, index, name, subtitle, theme, paths, spots, walls, camp, camp_hp, waves,
                 peak, bosses, hp_mult, boss_mult, budget_mult, armor_bonus, decor_density, seed,
                 coin_mult=1.0, tunnel=None, budget_late=None, hp_growth=0.12):
        self.index = index
        self.name = name
        self.subtitle = subtitle
        self.theme = theme
        self.paths = paths
        self.spots = spots
        self.walls = walls
        self.camp = camp
        self.camp_hp = camp_hp
        self.waves = waves
        self.peak = peak
        self.bosses = bosses
        self.hp_mult = hp_mult              # zombie health multiplier
        self.boss_mult = boss_mult          # boss health multiplier (fixed for the map)
        self.budget_mult = budget_mult      # how many zombies per wave (first wave) ...
        self.budget_late = budget_late or budget_mult   # ... rising to this by the last wave
        self.armor_bonus = armor_bonus      # extra armor chance
        self.decor_density = decor_density
        self.seed = seed
        self.coin_mult = coin_mult          # scales coins dropped by zombies
        self.tunnel = tunnel
        self.hp_growth = hp_growth          # zombie health added per difficulty level

    @property
    def boss_count(self):
        return sum(len(v) for v in self.bosses.values())


MAPS = [
    MapDef(
        0, "MEADOW", "A QUIET FIELD. ONE WINDING ROAD.", "meadow",
        paths=[[(-1, 5), (5, 5), (5, 17), (10, 17), (10, 8), (16, 8), (16, 18), (22, 18),
                (22, 5), (27, 5), (27, 12)]],
        spots=[(6, 13, "l"), (9, 12, "r"), (15, 14, "r"),
               (19, 17, "d"), (21, 10, "r"), (25, 6, "u"), (26, 9, "r")],
        walls=[(7, 9, "v", 3), (12, 13, "h", 3), (19, 9, "v", 3), (23, 9, "h", 2)],
        camp=(27.5, 15.5), camp_hp=500, waves=7, peak=10, bosses={7: ["boss"]},
        hp_mult=0.9, boss_mult=1.0, budget_mult=1.0, armor_bonus=0.0,
        decor_density=0.09, seed=11, hp_growth=0.08),     # the gentle first map
    MapDef(
        1, "FOREST", "DARK WOODS. A LONG ROAD AND MANY TREES.", "forest",
        paths=[[(14, -1), (14, 3), (3, 3), (3, 9), (9, 9), (9, 6), (20, 6), (20, 3), (28, 3),
                (28, 10), (13, 10), (13, 15), (4, 15), (4, 19), (18, 19), (18, 15), (21, 15)]],
        spots=[(8, 4, "u"), (6, 8, "d"), (21, 4, "l"),
               (22, 11, "u"), (12, 12, "r"), (8, 16, "u"), (10, 18, "d"),
               (17, 17, "r")],
        walls=[(6, 5, "v", 2), (15, 8, "h", 3), (7, 13, "h", 3), (24, 5, "v", 3),
               (13, 17, "h", 3)],
        camp=(25.0, 16.0), camp_hp=550, waves=10, peak=13, bosses={5: ["boss"], 10: ["queen"]},
        hp_mult=1.25, boss_mult=1.33, budget_mult=1.2, armor_bonus=0.05,
        decor_density=0.26, seed=23, coin_mult=0.85, budget_late=1.7,
        tunnel={"trail": [(1, 12), (5, 12), (5, 15)], "opens": 7, "arcade_level": 6}),
    MapDef(
        2, "WASTELAND", "TWO ROADS MEET. THE DEAD COME FROM BOTH.", "wasteland",
        paths=[[(-1, 4), (7, 4), (7, 13), (13, 13), (13, 19), (20, 19), (20, 9), (24, 9),
                (24, 14), (26, 14)],
               [(23, -1), (23, 5), (16, 5), (16, 9), (13, 9), (13, 19), (20, 19), (20, 9),
                (24, 9), (24, 14), (26, 14)]],
        spots=[(6, 7, "r"), (10, 12, "d"), (17, 8, "l"),
               (12, 16, "r"), (16, 18, "d"), (21, 13, "l"), (22, 10, "u"), (25, 12, "l")],
        walls=[(2, 8, "h", 3), (10, 7, "v", 3), (15, 16, "h", 3), (18, 10, "v", 3),
               (18, 2, "h", 3)],
        camp=(28.5, 14.0), camp_hp=600, waves=15, peak=15,
        bosses={5: ["boss"], 10: ["queen"], 15: ["boss", "queen"]},
        hp_mult=1.75, boss_mult=1.73, budget_mult=1.35, armor_bonus=0.1,
        decor_density=0.08, seed=37, coin_mult=0.7, budget_late=1.75,
        tunnel={"trail": [(8, 21), (8, 17), (13, 17)], "opens": 8, "arcade_level": 6}),
]
