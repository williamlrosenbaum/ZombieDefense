"""Runtime map: road routes, solid tiles, decorations and camp layout."""
import bisect
import math
import random

from .. import config as C

SOLID_DECOR = ("rock", "car", "barrel", "log", "firebarrel", "haybale", "stump")


class Route:
    """A road as a polyline in screen pixels, walkable by distance."""

    def __init__(self, points):
        self.points = points
        self.cum = [0.0]
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            self.cum.append(self.cum[-1] + math.hypot(x1 - x0, y1 - y0))
        self.length = self.cum[-1]

    def at(self, dist):
        """Return (x, y, dir_x, dir_y) at `dist` pixels along the road."""
        dist = max(0.0, min(self.length, dist))
        i = max(0, min(len(self.points) - 2, bisect.bisect_right(self.cum, dist) - 1))
        (x0, y0), (x1, y1) = self.points[i], self.points[i + 1]
        seg = self.cum[i + 1] - self.cum[i] or 1.0
        t = (dist - self.cum[i]) / seg
        return x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, (x1 - x0) / seg, (y1 - y0) / seg

    def nearest(self, x, y, lo=0.0, hi=None):
        """Distance along the road of the point closest to (x, y), searching only the
        stretch of road between `lo` and `hi` (whole road by default)."""
        hi = self.length if hi is None else hi
        best, best_d = max(0.0, min(lo, self.length)), float("inf")
        for i, ((x0, y0), (x1, y1)) in enumerate(zip(self.points, self.points[1:])):
            if self.cum[i + 1] < lo or self.cum[i] > hi:
                continue
            dx, dy = x1 - x0, y1 - y0
            seg2 = dx * dx + dy * dy or 1.0
            t_lo = (lo - self.cum[i]) / (self.cum[i + 1] - self.cum[i] or 1.0)
            t_hi = (hi - self.cum[i]) / (self.cum[i + 1] - self.cum[i] or 1.0)
            t = ((x - x0) * dx + (y - y0) * dy) / seg2
            t = max(0.0, t_lo, min(1.0, t_hi, t))
            px, py = x0 + dx * t, y0 + dy * t
            d = (px - x) ** 2 + (py - y) ** 2
            if d < best_d:
                best_d, best = d, self.cum[i] + t * math.sqrt(seg2)
        return best


class GameMap:
    """Grid information for one MapDef."""

    def __init__(self, mapdef):
        self.d = mapdef
        self.cols, self.rows = C.GRID_W, C.GRID_H
        self.width, self.height = self.cols * C.TILE, self.rows * C.TILE
        self.path_tiles = set()
        self.routes = []
        for path in mapdef.paths:
            pts = [((c + 0.5) * C.TILE, (r + 0.5) * C.TILE) for c, r in path]
            self.routes.append(Route(pts))
            for (c0, r0), (c1, r1) in zip(path, path[1:]):
                steps = max(abs(c1 - c0), abs(r1 - r0))
                for s in range(steps + 1):
                    c = c0 + (c1 - c0) * s // max(1, steps)
                    r = r0 + (r1 - r0) * s // max(1, steps)
                    if self.in_bounds(c, r):
                        self.path_tiles.add((c, r))
        self.trail_tiles = set()
        self.tunnel_route = None
        self.tunnel_mouth = None
        if mapdef.tunnel:
            self._build_tunnel(mapdef.tunnel["trail"])
        self.spots = list(mapdef.spots)
        self.spot_tiles = {(c, r) for c, r, _f in self.spots}
        self.camp_px = (mapdef.camp[0] * C.TILE, mapdef.camp[1] * C.TILE)
        self.wall_tiles = set()
        for col, row, orient, length in mapdef.walls:
            for i in range(length):
                tile = (col + i, row) if orient == "h" else (col, row + i)
                if tile not in self.path_tiles and tile not in self.spot_tiles:
                    self.wall_tiles.add(tile)
        self.solid = set(self.wall_tiles)
        if self.tunnel_mouth:
            self.solid.add(self.tunnel_mouth)       # you can't stand in the hole
        self.camp_props = []
        self._layout_camp()
        self.decor = []
        self._place_decor()

    def in_bounds(self, c, r):
        return 0 <= c < self.cols and 0 <= r < self.rows

    # ------------------------------------------------------------ tunnel
    def _build_tunnel(self, trail):
        """The tunnel's dirt trail joins the first road; its route then follows that
        road the rest of the way to the camp."""
        t = C.TILE
        self.tunnel_mouth = trail[0]
        for (c0, r0), (c1, r1) in zip(trail, trail[1:]):
            steps = max(abs(c1 - c0), abs(r1 - r0))
            for s in range(steps + 1):
                tile = (c0 + (c1 - c0) * s // max(1, steps), r0 + (r1 - r0) * s // max(1, steps))
                if tile not in self.path_tiles:
                    self.trail_tiles.add(tile)
        self.path_tiles |= self.trail_tiles
        pts = [((c + 0.5) * t, (r + 0.5) * t) for c, r in trail]
        road = self.routes[0]
        jx, jy = pts[-1]
        d = road.nearest(jx, jy)
        rest = [p for p, cum in zip(road.points, road.cum) if cum > d + 1]
        self.tunnel_route = Route(pts + rest)

    # ------------------------------------------------------------ camp
    def entrance_dir(self):
        """Unit vector (snapped to 4 directions) from camp centre to where zombies arrive."""
        ends = [route.points[-1] for route in self.routes]
        ex = sum(p[0] for p in ends) / len(ends) - self.camp_px[0]
        ey = sum(p[1] for p in ends) / len(ends) - self.camp_px[1]
        if abs(ex) > abs(ey):
            return (1 if ex > 0 else -1, 0)
        return (0, 1 if ey > 0 else -1)

    def _layout_camp(self):
        ex, ey = self.entrance_dir()
        # template written for an entrance at the top (0, -1); rotate to match
        ang = math.atan2(ey, ex) - math.atan2(-1, 0)
        ca, sa = round(math.cos(ang)), round(math.sin(ang))
        cx, cy = self.camp_px
        t = C.TILE

        def place(kind, tx, ty, solid=None):
            """`solid` is half the width and height of what blocks the way, in tiles. Only tiles
            that are at least half covered count: anything less feels like an invisible wall."""
            x = cx + (tx * ca - ty * sa) * t
            y = cy + (tx * sa + ty * ca) * t
            self.camp_props.append((kind, x, y))
            if solid:
                for c in covered(x / t, solid[0]):
                    for r in covered(y / t, solid[1]):
                        if (c, r) not in self.path_tiles and self.in_bounds(c, r):
                            self.solid.add((c, r))

        def covered(middle, half):
            lo, hi = middle - half, middle + half
            enough = min(1.0, hi - lo) * 0.5 - 0.01
            return [i for i in range(int(lo // 1), int(hi // 1) + 1)
                    if min(hi, i + 1) - max(lo, i) >= enough]

        tent, box = (1.05, 0.85), (0.45, 0.4)
        place("tent", -2.1, 1.7, tent)
        place("tent2", 2.1, 1.7, tent)
        place("ammo", -2.7, -0.7, box)
        place("crate", 2.7, -0.6, box)
        place("crate", 3.0, 0.3)
        # logs around the fire: side logs stay vertical unless the layout is turned 90 degrees
        upright = ca != 0
        place("logh" if upright else "logv", 0.0, 1.0)
        place("logv" if upright else "logh", -1.1, 0.0)
        place("logv" if upright else "logh", 1.1, 0.0)
        for k in range(16):                     # sandbag ring with a gap at the entrance
            a = -math.pi / 2 + (k + 0.5) * math.tau / 16
            if abs(math.atan2(math.sin(a + math.pi / 2), math.cos(a + math.pi / 2))) < 0.55:
                continue
            place("sandbag", math.cos(a) * 3.6, math.sin(a) * 3.3)

    # ------------------------------------------------------------ decorations
    def _place_decor(self):
        from ..content.art_tiles import THEMES
        weights = THEMES[self.d.theme].decor_weights
        kinds, w = list(weights), list(weights.values())
        tall = {"tree", "pine", "oak", "deadtree"}
        rng = random.Random(self.d.seed * 7 + 1)
        ccx, ccy = self.d.camp
        blocked = set()
        for (c, r) in self.path_tiles | self.spot_tiles | self.wall_tiles:
            for dc in (-1, 0, 1):
                for dr in (-1, 0, 1):
                    blocked.add((c + dc, r + dr))
        for r in range(self.rows):
            for c in range(self.cols):
                if (c, r) in blocked or (c, r) in self.solid:
                    continue
                if math.hypot(c + 0.5 - ccx, r + 0.5 - ccy) < 4.6:
                    continue
                if rng.random() >= self.d.decor_density:
                    continue
                kind = rng.choices(kinds, w)[0]
                if kind in tall and any((c + dc, r + dr) in self.path_tiles or
                                        (c + dc, r + dr) in self.spot_tiles
                                        for dc in (-2, -1, 0, 1, 2) for dr in (-2, -1, 0, 1, 2)):
                    continue
                solid = kind in tall or kind in SOLID_DECOR
                # keep the ground around every defense pad open, so you can always
                # walk straight up to it
                if solid and any((c + dc, r + dr) in self.spot_tiles
                                 for dc in (-2, -1, 0, 1, 2) for dr in (-2, -1, 0, 1, 2)):
                    continue
                self.decor.append((kind, c, r))
                if solid:
                    self.solid.add((c, r))

    # ------------------------------------------------------------ collision
    def is_solid(self, x, y):
        return (int(x // C.TILE), int(y // C.TILE)) in self.solid

    def is_wall(self, x, y):
        return (int(x // C.TILE), int(y // C.TILE)) in self.wall_tiles

    def wall_hit(self, x0, y0, x1, y1):
        """Fraction (0..1) along a shot where it first enters a cover wall, or None."""
        if not self.wall_tiles:
            return None
        length = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(length / 6))
        for i in range(1, steps + 1):
            t = i / steps
            if self.is_wall(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t):
                return max(0.0, t - 1.0 / steps)
        return None

    def resolve_circle(self, x, y, radius):
        """Push a circle out of solid tiles and keep it on screen."""
        t = C.TILE
        for c in range(int((x - radius) // t), int((x + radius) // t) + 1):
            for r in range(int((y - radius) // t), int((y + radius) // t) + 1):
                if (c, r) not in self.solid:
                    continue
                nx = max(c * t, min(x, c * t + t))
                ny = max(r * t, min(y, r * t + t))
                dx, dy = x - nx, y - ny
                d = math.hypot(dx, dy)
                if d < radius:
                    if d < 1e-6:
                        dx, dy, d = 0.0, -1.0, 1.0
                    push = radius - d
                    x += dx / d * push
                    y += dy / d * push
        x = max(radius, min(self.width - radius, x))
        y = max(radius, min(self.height - radius, y))
        return x, y
