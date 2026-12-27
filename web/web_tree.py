"""The wheel that shows every upgrade tree: you in the middle, and each step one ring further out.
The steps taken are lit, what can come next is bright, and what is locked is dark. The pause menu opens
it, and so does T."""
import math

from web_levels import COLORS, TREES, rival, tree_of

from zombie_defense import config as C
from zombie_defense.content import art_characters as AC
from zombie_defense.engine.pixels import PixelBuffer
from zombie_defense.engine.scene import Scene
from zombie_defense.engine.ui import Panel, Text, wrap
from zombie_defense.game.hud import DIM, GREEN, RED, WHITE

CX, CY = 376, 384                       # the middle of the wheel on screen
RINGS = [50, 118, 186, 252, 310, 368]   # radii: the middle, then the outside of each step's ring
PARTS = [4, 8, 16, 8, 8]                # how many pieces each ring is cut into
LAST = len(PARTS) - 1                   # the ring of the special abilities
EDGE = (44, 46, 54)
CORE = (120, 124, 134)


def pieces():
    """[ring][piece] -> node, clockwise from the top."""
    branches = [b for tree in TREES for b in tree.kids]
    return [TREES, branches, [n for b in branches for n in b.kids], [b.extra for b in branches],
            [b.ability for b in branches]]


def piece_at(dx, dy):
    """(ring, piece) for a spot this far from the middle, or None."""
    r = math.hypot(dx, dy)
    if not RINGS[0] < r < RINGS[-1]:
        return None
    ring = next(i for i in range(len(PARTS)) if r < RINGS[i + 1])
    turn = math.atan2(dx, -dy) % math.tau / math.tau
    return ring, int(turn * PARTS[ring]) % PARTS[ring]


_runs = []


def runs():
    """The wheel as rows of (x, width, what): worked out once, then only coloured in. `what` is a
    (ring, piece), "edge" or "core". Only a quarter is measured; the rest is the same, turned."""
    if _runs:
        return _runs
    n = RINGS[-1] // C.SCALE + 2
    rim = 3.0                                       # half the width of the dark lines, on screen
    quarter = []                                    # the part to the right of and above the middle
    for y in range(n):
        row = []
        for x in range(n):
            dx, dy = (x + 0.5) * C.SCALE, (y + 0.5) * C.SCALE
            r = math.hypot(dx, dy)
            if r > RINGS[-1] + rim:
                row.append(None)
            elif any(abs(r - ring) < rim for ring in RINGS):
                row.append("edge")
            elif r < RINGS[0]:
                row.append("core")
            else:
                ring, piece = piece_at(dx, -dy)
                a, each = math.atan2(dx, dy), math.tau / PARTS[ring]
                off = abs((a + each / 2) % each - each / 2) * r
                row.append("edge" if off < rim else (ring, piece))
        quarter.append(row)

    def at(x, y):                                   # x, y from the middle; y goes down
        turns = 0
        while not (x >= 0 and y < 0):
            x, y = y, -x - 1                        # a quarter turn back
            turns += 1
        what = quarter[-y - 1][x]
        if isinstance(what, tuple):
            ring, piece = what
            return ring, (piece + turns * PARTS[ring] // 4) % PARTS[ring]
        return what

    for y in range(-n, n):
        row, start, last = [], -n, None
        for x in range(-n, n + 1):
            what = at(x, y) if x < n else None
            if what != last:
                if last is not None:
                    row.append((start + n, x - start, last))
                start, last = x, what
        _runs.append(row)
    return _runs


def wheel(colors):
    rows = runs()
    b = PixelBuffer(len(rows), len(rows))
    for y, row in enumerate(rows):
        for x, w, what in row:
            i = (y * b.w + x) * 4
            b.data[i:i + w * 4] = bytes(colors[what] + (255,)) * w
    return b.to_photo()


def mix(a, b, t):
    return tuple(int(p + (q - p) * t) for p, q in zip(a, b))


class TreeScene(Scene):
    def __init__(self, app, upgrades):
        super().__init__(app)
        self.upgrades = upgrades
        self.nodes = pieces()

    def state(self, ring, piece):
        """have / next / open (can still be reached) / locked"""
        node, ups = self.nodes[ring][piece], self.upgrades
        if ups.has(node.key):
            return "have"
        tree, branch = tree_of(node), self.nodes[1][piece * 8 // PARTS[ring]] if ring else None
        if node in ups.next_steps(tree):
            return "next"
        path = ups.paths[tree.key]
        if ring < len(path) or ring == LAST and ups.finished or len(path) > 1 and branch is not path[1]:
            return "locked"
        return "open"

    def enter(self):
        self.rect(0, 0, C.SCREEN_W, C.SCREEN_H, "#12141e")
        colors = {"edge": EDGE, "core": CORE}
        for ring, count in enumerate(PARTS):
            for piece in range(count):
                base = COLORS[TREES[piece * 4 // count].key]
                shade = {"have": base, "next": mix(base, (30, 32, 44), 0.35),
                         "open": mix(base, (30, 32, 44), 0.62), "locked": (38, 40, 50)}
                colors[(ring, piece)] = shade[self.state(ring, piece)]
        self.pictures = [wheel(colors)]             # kept, or they would vanish from the screen
        self.image(CX, CY, self.pictures[0], "center")
        self.add(CX, CY, AC.player_sprite("rifle", 0))
        for ring, count in enumerate(PARTS):
            r = (RINGS[ring] + RINGS[ring + 1]) / 2
            for piece, node in enumerate(self.nodes[ring]):
                a = (piece + 0.5) / count * math.tau
                icon = node.icon()
                if self.state(ring, piece) == "locked":
                    icon = icon.tinted("#262832", 0.7)
                self.add(int(CX + r * math.sin(a)), int(CY - r * math.cos(a)), icon)
        tags = self.tags()
        for tree, x, y, anchor in zip(TREES, (742, 742, 12, 12), (16, 738, 738, 16), ("ne", "ne", "nw", "nw")):
            Text(self.canvas, tags, x, y, tree.name, COLORS[tree.key], 2, anchor)
        Panel(self.canvas, tags, 762, 60, 250, 420)
        Text(self.canvas, tags, 887, 24, "UPGRADE TREES", C.UI_GOLD, 3, "n")
        self.info = [Text(self.canvas, tags, 887, y, "", WHITE, scale, "n")
                     for y, scale in ((150, 2), (184, 2), (204, 2), (224, 2), (244, 2), (330, 2),
                                      (366, 2), (390, 2))]
        self.icon = self.image(887, 112, "", "center")
        for i, (line, color) in enumerate((("BRIGHT: YOURS", WHITE), ("DARK: LOCKED", DIM),
                                           ("POINT AT A PIECE", DIM), ("T OR ESC: BACK", DIM))):
            Text(self.canvas, tags, 887, 510 + i * 26, line, color, 2, "n")
        self.shown = None
        tree = self.upgrades.main_tree
        start = self.upgrades.paths[tree.key][-1] if tree else TREES[0]
        self.show_piece(next((ring, i) for ring in range(len(PARTS)) for i, node in enumerate(self.nodes[ring])
                             if node is start))

    def add(self, x, y, buf):
        self.pictures.append(buf.to_photo())
        self.image(x, y, self.pictures[-1], "center")

    def show_piece(self, spot):
        if spot == self.shown:
            return
        self.shown = spot
        ring, piece = spot
        node = self.nodes[ring][piece]
        self.icon_picture = node.icon().to_photo(3)
        self.canvas.itemconfigure(self.icon, image=self.icon_picture)
        note, color = {"have": ("YOU HAVE THIS", GREEN), "next": ("CAN COME NEXT", C.UI_GOLD),
                       "open": ("STILL OPEN", WHITE), "locked": ("LOCKED", RED)}[self.state(ring, piece)]
        does = wrap(node.does, 2, 226).split("\n") + [""] * 4
        self.info[0].set(node.name, COLORS[TREES[piece * 4 // PARTS[ring]].key])
        for i in range(4):
            self.info[1 + i].set(does[i], WHITE)
        self.info[5].set("SPECIAL ABILITY" if ring == LAST else "STEP %d" % (ring + 1), DIM)
        self.info[6].set(note, color)
        other = rival(node)
        self.info[7].set("ONLY ONE PER RUN" if ring == LAST else "OR " + other.name if other else "", DIM)

    def update(self, dt):
        if self.input.hit("escape", "t"):
            self.app.pop()
            return
        if self.input.mouse_moved:
            mx, my = self.input.mouse
            spot = piece_at(mx - CX, my - CY)
            if spot:
                self.show_piece(spot)
