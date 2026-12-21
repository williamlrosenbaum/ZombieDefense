"""Pixel buffers: draw pixel art in code and turn it into Tk images.

Everything is drawn at 1x resolution into a PixelBuffer (an RGBA bytearray),
encoded to PNG with zlib, loaded by Tk and zoomed up to screen scale.
"""
import math
import random
import struct
import zlib
import tkinter as tk

from ..config import SCALE


def rgb(value, alpha=255):
    """Accept '#rrggbb', (r, g, b) or (r, g, b, a) and return an RGBA tuple."""
    if isinstance(value, str):
        value = value.lstrip("#")
        return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16), alpha)
    if len(value) == 3:
        return (value[0], value[1], value[2], alpha)
    return tuple(value)


def shade(color, factor):
    """Lighten (factor > 1) or darken (factor < 1) a colour."""
    r, g, b, a = rgb(color)
    return (min(255, int(r * factor)), min(255, int(g * factor)), min(255, int(b * factor)), a)


def mix(c1, c2, t):
    a, b = rgb(c1), rgb(c2)
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(4))


def encode_png(width, height, rgba):
    """Encode raw RGBA bytes as a PNG file (no external libraries)."""
    stride = width * 4
    raw = b"".join(b"\x00" + bytes(rgba[y * stride:(y + 1) * stride]) for y in range(height))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


class PixelBuffer:
    """A small RGBA image with drawing primitives for making pixel art."""

    def __init__(self, width, height, fill=None):
        self.w = width
        self.h = height
        if fill is None:
            self.data = bytearray(width * height * 4)
        else:
            self.data = bytearray(bytes(rgb(fill)) * (width * height))

    # ------------------------------------------------------------ basics
    def copy(self):
        other = PixelBuffer(self.w, self.h)
        other.data[:] = self.data
        return other

    def get(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 4
            return tuple(self.data[i:i + 4])
        return (0, 0, 0, 0)

    def set(self, x, y, color):
        x, y = int(x), int(y)
        if not (0 <= x < self.w and 0 <= y < self.h):
            return
        c = rgb(color)
        i = (y * self.w + x) * 4
        if c[3] >= 255 or self.data[i + 3] == 0:
            self.data[i:i + 4] = bytes(c)
        elif c[3] > 0:
            t = c[3] / 255.0
            d = self.data
            d[i] = int(d[i] + (c[0] - d[i]) * t)
            d[i + 1] = int(d[i + 1] + (c[1] - d[i + 1]) * t)
            d[i + 2] = int(d[i + 2] + (c[2] - d[i + 2]) * t)
            d[i + 3] = max(d[i + 3], c[3])

    def opaque(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h and self.data[(y * self.w + x) * 4 + 3] > 0

    # ------------------------------------------------------------ shapes
    def rect(self, x, y, w, h, color):
        c = rgb(color)
        x0, y0 = max(0, int(x)), max(0, int(y))
        x1, y1 = min(self.w, int(x + w)), min(self.h, int(y + h))
        if x1 <= x0 or y1 <= y0:
            return
        if c[3] >= 255:
            row = bytes(c) * (x1 - x0)
            for yy in range(y0, y1):
                i = (yy * self.w + x0) * 4
                self.data[i:i + len(row)] = row
        else:
            for yy in range(y0, y1):
                for xx in range(x0, x1):
                    self.set(xx, yy, c)

    def frame(self, x, y, w, h, color):
        self.rect(x, y, w, 1, color)
        self.rect(x, y + h - 1, w, 1, color)
        self.rect(x, y, 1, h, color)
        self.rect(x + w - 1, y, 1, h, color)

    def ellipse(self, cx, cy, rx, ry, color):
        c = rgb(color)
        rx, ry = max(rx, 0.5), max(ry, 0.5)
        for yy in range(int(cy - ry - 1), int(cy + ry + 2)):
            for xx in range(int(cx - rx - 1), int(cx + rx + 2)):
                dx = (xx + 0.5 - cx) / rx
                dy = (yy + 0.5 - cy) / ry
                if dx * dx + dy * dy <= 1.0:
                    self.set(xx, yy, c)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def ring(self, cx, cy, r, color, thickness=1.0):
        c = rgb(color)
        for yy in range(int(cy - r - 1), int(cy + r + 2)):
            for xx in range(int(cx - r - 1), int(cx + r + 2)):
                d = math.hypot(xx + 0.5 - cx, yy + 0.5 - cy)
                if r - thickness <= d <= r:
                    self.set(xx, yy, c)

    def line(self, x0, y0, x1, y1, color, width=1):
        c = rgb(color)
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
        for s in range(steps + 1):
            t = s / steps
            x = x0 + (x1 - x0) * t
            y = y0 + (y1 - y0) * t
            if width <= 1:
                self.set(int(x), int(y), c)
            else:
                self.circle(x + 0.5, y + 0.5, width / 2.0, c)

    def polygon(self, points, color):
        """Fill a polygon given as [(x, y), ...] using even-odd scanlines."""
        c = rgb(color)
        ys = [p[1] for p in points]
        n = len(points)
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            sy = yy + 0.5
            xs = []
            for i in range(n):
                (ax, ay), (bx, by) = points[i], points[(i + 1) % n]
                if (ay <= sy < by) or (by <= sy < ay):
                    xs.append(ax + (sy - ay) * (bx - ax) / (by - ay))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                for xx in range(int(math.ceil(xs[i] - 0.5)), int(math.floor(xs[i + 1] - 0.5)) + 1):
                    self.set(xx, yy, c)

    def speckle(self, x, y, w, h, colors, density, rng=None):
        """Sprinkle random pixels (grass, dirt and stone texture)."""
        rng = rng or random
        for _ in range(int(w * h * density)):
            self.set(x + rng.randrange(w), y + rng.randrange(h), rng.choice(colors))

    # ------------------------------------------------------------ compositing
    def blit(self, other, x, y):
        x, y = int(x), int(y)
        for yy in range(other.h):
            ty = y + yy
            if not 0 <= ty < self.h:
                continue
            for xx in range(other.w):
                tx = x + xx
                if not 0 <= tx < self.w:
                    continue
                i = (yy * other.w + xx) * 4
                a = other.data[i + 3]
                if a:
                    self.set(tx, ty, tuple(other.data[i:i + 4]))

    def blit_opaque(self, other, x, y):
        """Fast row copy for a fully opaque tile that lies inside the buffer."""
        row_bytes = other.w * 4
        for yy in range(other.h):
            src = yy * row_bytes
            dst = ((y + yy) * self.w + x) * 4
            self.data[dst:dst + row_bytes] = other.data[src:src + row_bytes]

    def outline(self, color, diagonal=False):
        """Return a copy with a 1px outline drawn around every opaque pixel."""
        out = self.copy()
        c = rgb(color)
        offsets = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        if diagonal:
            offsets += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
        for y in range(self.h):
            for x in range(self.w):
                if self.opaque(x, y):
                    continue
                if any(self.opaque(x + dx, y + dy) for dx, dy in offsets):
                    out.set(x, y, c)
        return out

    def tinted(self, color, amount):
        """Return a copy blended toward a colour (hit flashes, armor tints)."""
        out = self.copy()
        c = rgb(color)
        d = out.data
        for i in range(0, len(d), 4):
            if d[i + 3]:
                d[i] = int(d[i] + (c[0] - d[i]) * amount)
                d[i + 1] = int(d[i + 1] + (c[1] - d[i + 1]) * amount)
                d[i + 2] = int(d[i + 2] + (c[2] - d[i + 2]) * amount)
        return out

    def faded(self, alpha_factor):
        out = self.copy()
        d = out.data
        for i in range(3, len(d), 4):
            d[i] = int(d[i] * alpha_factor)
        return out

    def rotated(self, angle):
        """Nearest-neighbour rotation about the centre (same size output).

        Sprites are drawn facing +x (right) with their content kept inside the
        inscribed circle, so rotating never clips them.
        """
        out = PixelBuffer(self.w, self.h)
        cx, cy = self.w / 2.0, self.h / 2.0
        ca, sa = math.cos(-angle), math.sin(-angle)
        src, dst, w, h = self.data, out.data, self.w, self.h
        for y in range(h):
            dy = y + 0.5 - cy
            for x in range(w):
                dx = x + 0.5 - cx
                sx = int(math.floor(cx + dx * ca - dy * sa))
                sy = int(math.floor(cy + dx * sa + dy * ca))
                if 0 <= sx < w and 0 <= sy < h:
                    si = (sy * w + sx) * 4
                    if src[si + 3]:
                        di = (y * w + x) * 4
                        dst[di:di + 4] = src[si:si + 4]
        return out

    def flipped(self, horizontal=True):
        out = PixelBuffer(self.w, self.h)
        for y in range(self.h):
            for x in range(self.w):
                sx, sy = (self.w - 1 - x, y) if horizontal else (x, self.h - 1 - y)
                si = (sy * self.w + sx) * 4
                di = (y * self.w + x) * 4
                out.data[di:di + 4] = self.data[si:si + 4]
        return out

    def scaled(self, factor):
        """Integer nearest-neighbour upscale (used for big title text)."""
        out = PixelBuffer(self.w * factor, self.h * factor)
        for y in range(self.h):
            row = bytearray()
            for x in range(self.w):
                i = (y * self.w + x) * 4
                row += self.data[i:i + 4] * factor
            for k in range(factor):
                di = ((y * factor + k) * out.w) * 4
                out.data[di:di + len(row)] = row
        return out

    # ------------------------------------------------------------ export
    def to_png(self):
        return encode_png(self.w, self.h, self.data)

    def to_photo(self, scale=SCALE):
        """Create a Tk PhotoImage, zoomed to screen scale."""
        img = tk.PhotoImage(data=self.to_png(), format="png")
        if scale != 1:
            img = img.zoom(scale, scale)
        return img
