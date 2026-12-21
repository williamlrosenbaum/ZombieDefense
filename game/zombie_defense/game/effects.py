"""Short-lived visuals: animations, particles, decals and floating text."""
import math
import random

from .entity import Entity, SpriteItem
from ..engine.font import FONT


class Animation(Entity):
    """Plays a list of images once at a point (explosions, muzzle flashes)."""

    def __init__(self, world, x, y, frames, fps=15, layer="effect"):
        super().__init__(world, x, y)
        self.frames = frames
        self.fps = fps
        self.t = 0.0
        self.sprite = SpriteItem(world, layer)

    def update(self, dt):
        self.t += dt
        if self.t * self.fps >= len(self.frames):
            self.remove()

    def render(self):
        if self.alive:
            i = min(len(self.frames) - 1, int(self.t * self.fps))
            self.sprite.set(self.frames[i], self.x, self.y)

    def remove(self):
        super().remove()
        self.sprite.delete()


class FallAnimation(Animation):
    """A zombie falling over; when the last frame has played it leaves its body as a decal."""

    def __init__(self, world, x, y, frames, fps, body, life):
        super().__init__(world, x, y, frames, fps, "actor")
        self.body, self.life = body, life

    def update(self, dt):
        self.t += dt
        if self.t * self.fps >= len(self.frames):
            self.world.effects.decal(self.x, self.y, self.body, self.life)
            self.remove()


class Decal(Entity):
    """A ground stain (blood, corpse) that disappears after a while."""

    def __init__(self, world, x, y, img, life=10.0):
        super().__init__(world, x, y)
        self.life = life
        self.sprite = SpriteItem(world, "decal")
        self.sprite.set(img, x, y)

    def update(self, dt):
        self.life -= dt
        if self.life <= 0:
            self.remove()

    def render(self):
        self.sprite.set(self.sprite.img, self.x, self.y)

    def remove(self):
        super().remove()
        self.sprite.delete()


class Particle(Entity):
    """A tiny coloured square with velocity and drag (blood drops, sparks, shells)."""

    def __init__(self, world, x, y, vx, vy, color, life=0.5, size=3, drag=4.0):
        super().__init__(world, x, y)
        self.vx, self.vy = vx, vy
        self.life = life
        self.size = size
        self.drag = drag
        self.item = world.new_item("rect", "effect", fill=color)

    def update(self, dt):
        self.life -= dt
        if self.life <= 0:
            self.remove()
            return
        k = max(0.0, 1.0 - self.drag * dt)
        self.vx *= k
        self.vy *= k
        self.x += self.vx * dt
        self.y += self.vy * dt

    def render(self):
        if self.alive:
            x, y = self.x + self.world.ox, self.y + self.world.oy
            s = self.size
            self.world.canvas.coords(self.item, x, y, x + s, y + s)

    def remove(self):
        super().remove()
        self.world.canvas.delete(self.item)


class FloatText(Entity):
    """Text that rises and vanishes (+5 coins, damage numbers, messages)."""

    def __init__(self, world, x, y, text, color, life=0.9, scale=2):
        super().__init__(world, x, y)
        self.life = life
        self.img = FONT.render(text, color, scale)
        self.sprite = SpriteItem(world, "overlay")

    def update(self, dt):
        self.life -= dt
        self.y -= 30 * dt
        if self.life <= 0:
            self.remove()

    def render(self):
        if self.alive:
            self.sprite.set(self.img, self.x, self.y)

    def remove(self):
        super().remove()
        self.sprite.delete()


class EffectSystem:
    """Spawns and owns all effects, with caps so heavy fights stay fast."""

    MAX_PARTICLES = 140
    MAX_DECALS = 70

    def __init__(self, world):
        self.world = world
        self.items = []
        self.decals = []
        self.particles = []

    def anim(self, x, y, prefix, count, fps=15, layer="effect"):
        a = self.world.assets
        self.items.append(Animation(self.world, x, y, [a.img("%s_%d" % (prefix, i))
                                                       for i in range(count)], fps, layer))

    def anim_frames(self, x, y, frames, fps=15, layer="effect"):
        self.items.append(Animation(self.world, x, y, frames, fps, layer))

    def fall(self, x, y, frames, fps, body, life):
        self.items.append(FallAnimation(self.world, x, y, frames, fps, body, life))

    def decal(self, x, y, img, life=10.0):
        if len(self.decals) >= self.MAX_DECALS:
            self.decals.pop(0).remove()
        self.decals.append(Decal(self.world, x, y, img, life))

    def particle(self, x, y, vx, vy, color, life=0.5, size=3, drag=4.0):
        if len(self.particles) >= self.MAX_PARTICLES:
            self.particles.pop(0).remove()
        self.particles.append(Particle(self.world, x, y, vx, vy, color, life, size, drag))

    def blood(self, x, y, angle=None, amount=5, color="#9a1010"):
        for _ in range(amount):
            a = (angle if angle is not None else random.uniform(0, math.tau)) + random.uniform(-0.7, 0.7)
            sp = random.uniform(60, 200)
            self.particle(x, y, math.cos(a) * sp, math.sin(a) * sp, color,
                          random.uniform(0.2, 0.45), random.choice((2, 3, 4)))
        if random.random() < 0.35:
            self.decal(x + random.uniform(-6, 6), y + random.uniform(-6, 6),
                       self.world.assets.img("blood_%d" % random.randrange(3)), 12.0)

    def sparks(self, x, y, amount=5, color="#ffe8a0"):
        for _ in range(amount):
            a = random.uniform(0, math.tau)
            sp = random.uniform(80, 220)
            self.particle(x, y, math.cos(a) * sp, math.sin(a) * sp, color, 0.25, 2, 6.0)

    def text(self, x, y, text, color, life=0.9, scale=2):
        self.items.append(FloatText(self.world, x, y, text, color, life, scale))

    def update(self, dt):
        for group in (self.items, self.decals, self.particles):
            for e in group:
                e.update(dt)
            group[:] = [e for e in group if e.alive]

    def render(self):
        for group in (self.items, self.decals, self.particles):
            for e in group:
                e.render()
