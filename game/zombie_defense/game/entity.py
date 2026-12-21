"""Base classes for things that live in the world and draw themselves."""
import math

LAYERS = ["ground", "decal", "defense", "pickup", "actor", "projectile", "effect", "overlay",
          "hud", "top"]


class SpriteItem:
    """One canvas image item that only talks to Tk when something changed."""

    def __init__(self, world, layer):
        self.world = world
        self.canvas = world.canvas
        self.item = world.new_item("image", layer)
        self.img = None
        self.pos = None
        self.hidden = False

    def set(self, img, x, y):
        if img is not self.img:
            self.img = img
            self.canvas.itemconfigure(self.item, image=img)
        pos = (int(x + self.world.ox), int(y + self.world.oy))
        if pos != self.pos:
            self.pos = pos
            self.canvas.coords(self.item, pos[0], pos[1])
        if self.hidden:
            self.show()

    def hide(self):
        if not self.hidden:
            self.hidden = True
            self.canvas.itemconfigure(self.item, state="hidden")

    def show(self):
        self.hidden = False
        self.canvas.itemconfigure(self.item, state="normal")

    def delete(self):
        self.canvas.delete(self.item)


class Entity:
    """Something with a position that updates every step and renders every frame."""

    radius = 10.0

    def __init__(self, world, x, y):
        self.world = world
        self.x = float(x)
        self.y = float(y)
        self.alive = True

    def update(self, dt):
        pass

    def render(self):
        pass

    def remove(self):
        """Delete canvas items. Subclasses extend this for extra items."""
        self.alive = False

    def dist_to(self, other):
        return math.hypot(other.x - self.x, other.y - self.y)

    def angle_to(self, other):
        return math.atan2(other.y - self.y, other.x - self.x)


def segment_hits_circle(x0, y0, x1, y1, cx, cy, r):
    """Return t (0..1) where segment first touches the circle, or None."""
    dx, dy = x1 - x0, y1 - y0
    fx, fy = x0 - cx, y0 - cy
    a = dx * dx + dy * dy
    if a < 1e-9:
        return 0.0 if fx * fx + fy * fy <= r * r else None
    b = 2 * (fx * dx + fy * dy)
    c = fx * fx + fy * fy - r * r
    if c <= 0:
        return 0.0
    disc = b * b - 4 * a * c
    if disc < 0:
        return None
    t = (-b - math.sqrt(disc)) / (2 * a)
    return t if 0.0 <= t <= 1.0 else None


def angle_diff(a, b):
    """Smallest signed difference between two angles."""
    return (a - b + math.pi) % math.tau - math.pi
