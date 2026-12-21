"""UI widgets drawn on the Tk canvas: text, panels, bars and menus."""
from .font import FONT
from .pixels import PixelBuffer
from .. import config as C

_overlay_cache = {}


def dim_image(alpha=150, color=(0, 0, 0), width=C.SCREEN_W, height=C.SCREEN_H):
    """A translucent rectangle (full screen by default) used to darken what is below."""
    key = (alpha, color, width, height)
    if key not in _overlay_cache:
        block = next(b for b in (32, 16, 8, 4, 2, 1) if width % b == 0 and height % b == 0)
        buf = PixelBuffer(width // block, height // block, fill=color + (alpha,))
        _overlay_cache[key] = buf.to_photo(block)
    return _overlay_cache[key]


def wrap(text, scale, width):
    """Break text into lines (joined with newlines) that fit `width` screen pixels.
    Newlines already in the text are kept (paragraphs, blank lines)."""
    lines = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            trial = (line + " " + word).strip()
            if line and FONT.measure(trial, scale)[0] > width:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    return "\n".join(lines)


class Text:
    """A line (or block) of pixel-font text shown as one canvas image."""

    def __init__(self, canvas, tags, x, y, text="", color=C.UI_TEXT, scale=2, anchor="nw",
                 shadow=True, gradient=False, outline=None):
        self.canvas = canvas
        self.x, self.y = x, y
        self.scale = scale
        self.anchor = anchor
        self.shadow = shadow
        self.gradient = gradient
        self.outline = outline
        self._text = None
        self._color = None
        self._img = None
        self.item = canvas.create_image(x, y, anchor=anchor, tags=tags)
        self.set(text, color)

    def set(self, text, color=None):
        color = tuple(color or self._color or C.UI_TEXT)
        text = str(text)
        if text == self._text and color == self._color:
            return
        self._text, self._color = text, color
        if text:
            self._img = FONT.render(text, color, self.scale, self.shadow, self.gradient, self.outline)
            self.canvas.itemconfigure(self.item, image=self._img)
        else:
            self._img = None
            self.canvas.itemconfigure(self.item, image="")

    @property
    def text(self):
        return self._text

    def move_to(self, x, y):
        if (x, y) != (self.x, self.y):
            self.x, self.y = x, y
            self.canvas.coords(self.item, x, y)

    def visible(self, flag):
        self.canvas.itemconfigure(self.item, state="normal" if flag else "hidden")

    def size(self):
        return FONT.measure(self._text or " ", self.scale)


_BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]
_panel_cache = {}
_bar_cache = {}

# frame colours: a bevelled gunmetal frame with a thin brass inner line and brass corners
_OUTLINE = (6, 6, 14)
_METAL = [(184, 192, 214), (120, 128, 156), (70, 74, 100)]     # light, mid, dark
_BRASS = [(255, 226, 130), (222, 170, 70), (150, 100, 36), (80, 50, 20)]


def _gradient_rows(buf, x0, y0, w, h, top, bottom, alpha):
    """Fill a box with a dithered vertical gradient (fast: rows are built from 4 px tiles)."""
    n = 6
    pal = [tuple(int(top[j] + (bottom[j] - top[j]) * i / (n - 1)) for j in range(3))
           for i in range(n)]
    for yy in range(h):
        f = yy / max(1, h - 1) * (n - 1)
        tile = bytearray()
        for xx in range(4):
            c = pal[min(n - 1, int(f + _BAYER[((yy & 3) << 2) | (xx & 3)] / 16.0))]
            tile += bytes((c[0], c[1], c[2], alpha))
        row = (tile * (w // 4 + 2))[:w * 4]
        i = ((y0 + yy) * buf.w + x0) * 4
        buf.data[i:i + w * 4] = row


def panel_image(w, h, alpha=255, top=(36, 44, 92), bottom=(12, 14, 38)):
    """A window frame (w x h screen pixels): bevelled metal, brass corner plates and rivets."""
    key = (w, h, alpha, top, bottom)
    if key in _panel_cache:
        return _panel_cache[key]
    W, H = max(16, w // C.SCALE), max(16, h // C.SCALE)
    b = PixelBuffer(W, H)
    _gradient_rows(b, 4, 4, W - 8, H - 8, top, bottom, alpha)
    b.frame(0, 0, W, H, _OUTLINE)
    for k, col in enumerate(_METAL):             # top/left lit, bottom/right in shade
        b.rect(1 + k, 1 + k, W - 2 - 2 * k, 1, col)
        b.rect(1 + k, 1 + k, 1, H - 2 - 2 * k, col)
        dark = _METAL[2 - k] if k < 2 else _METAL[1]
        b.rect(1 + k, H - 2 - k, W - 2 - 2 * k, 1, dark)
        b.rect(W - 2 - k, 1 + k, 1, H - 2 - 2 * k, dark)
    b.rect(4, 4, W - 8, 1, _BRASS[1])            # brass inner line
    b.rect(4, 4, 1, H - 8, _BRASS[1])
    b.rect(4, H - 5, W - 8, 1, _BRASS[2])
    b.rect(W - 5, 4, 1, H - 8, _BRASS[2])
    b.rect(5, 5, W - 10, 1, (0, 0, 0, 110))      # inner shadow under the top edge
    b.rect(5, 5, 1, H - 10, (0, 0, 0, 80))
    for rx in range(24, W - 24, 40):             # rivets along top and bottom
        for ry in (1, H - 3):
            b.rect(rx, ry, 2, 2, _METAL[2])
            b.set(rx, ry, _METAL[0])
    for cx, cy in ((0, 0), (W - 9, 0), (0, H - 9), (W - 9, H - 9)):   # brass corner plates
        b.rect(cx, cy, 9, 9, _OUTLINE)
        b.rect(cx + 1, cy + 1, 7, 7, _BRASS[2])
        b.rect(cx + 1, cy + 1, 6, 1, _BRASS[0])
        b.rect(cx + 1, cy + 1, 1, 6, _BRASS[0])
        b.rect(cx + 2, cy + 7, 6, 1, _BRASS[3])
        b.rect(cx + 7, cy + 2, 1, 6, _BRASS[3])
        b.rect(cx + 2, cy + 2, 5, 5, _BRASS[1])
        b.rect(cx + 3, cy + 3, 3, 3, _BRASS[2])  # a sunken rivet in the middle
        b.set(cx + 3, cy + 3, _BRASS[0])
        b.set(cx + 5, cy + 5, _BRASS[3])
    img = b.to_photo()
    _panel_cache[key] = img
    return img


def bar_image(w, h):
    """The highlight behind the selected menu item: a brass-tinted band fading at the ends."""
    key = (w, h)
    if key not in _bar_cache:
        W, H = max(4, w // C.SCALE), max(3, h // C.SCALE)
        b = PixelBuffer(W, H)
        for x in range(W):
            edge = min(x, W - 1 - x)
            fade = min(1.0, edge / 6.0)
            for y in range(H):
                if _BAYER[((y & 3) << 2) | (x & 3)] / 16.0 >= fade:
                    continue
                if y == 0:
                    c = (255, 214, 110, 190)
                elif y == H - 1:
                    c = (110, 70, 20, 190)
                else:
                    c = (150, 104, 30, 120 + 40 * (y < H // 2))
                b.set(x, y, c)
        _bar_cache[key] = b.to_photo()
    return _bar_cache[key]


def select_frame(w, h, bright=True):
    """Brass corner brackets that mark the chosen card (w x h screen pixels)."""
    key = ("sel", w, h, bright)
    if key not in _bar_cache:
        W, H = w // C.SCALE, h // C.SCALE
        b = PixelBuffer(W, H)
        gold = _BRASS[0] if bright else _BRASS[1]
        line = _BRASS[1] + (200,) if bright else _BRASS[2] + (160,)
        b.frame(2, 2, W - 4, H - 4, line)
        for cx, cy, sx, sy in ((0, 0, 1, 1), (W - 1, 0, -1, 1), (0, H - 1, 1, -1),
                               (W - 1, H - 1, -1, -1)):
            for k in range(12):
                for t in range(3):
                    b.set(cx + sx * k, cy + sy * t, gold if t else _OUTLINE)
                    b.set(cx + sx * t, cy + sy * k, gold if t else _OUTLINE)
        _bar_cache[key] = b.to_photo()
    return _bar_cache[key]


def backdrop(scene, alpha=185):
    """The title painting, darkened: the background behind the menu screens."""
    scene.image(0, 0, scene.app.assets.scene_image("title"))
    scene.image(0, 0, dim_image(alpha, (6, 8, 22)))


class Panel:
    """An SNES-style window: a bevelled metal frame with brass corners and a dark
    gradient inside. alpha < 255 lets the picture behind show through."""

    def __init__(self, canvas, tags, x, y, w, h, alpha=255, top=(36, 44, 92), bottom=(12, 14, 38)):
        self.image = panel_image(int(w), int(h), alpha, top, bottom)
        self.items = [canvas.create_image(x, y, image=self.image, anchor="nw", tags=tags)]


class Bar:
    """A horizontal fill bar (health, progress, volume)."""

    def __init__(self, canvas, tags, x, y, w, h, color="#e04040", back="#301010",
                 border="#000000"):
        self.canvas = canvas
        self.x, self.y, self.w, self.h = x, y, w, h
        self.color = color
        self.border = canvas.create_rectangle(x - 2, y - 2, x + w + 2, y + h + 2, fill=border,
                                              outline="", tags=tags)
        self.back = canvas.create_rectangle(x, y, x + w, y + h, fill=back, outline="", tags=tags)
        self.fill = canvas.create_rectangle(x, y, x + w, y + h, fill=color, outline="", tags=tags)
        self.shine = canvas.create_rectangle(x, y, x + w, y + max(1, h // 4), fill="#ffffff",
                                             stipple="gray25", outline="", tags=tags)
        self._frac = None

    def set(self, frac, color=None):
        frac = max(0.0, min(1.0, frac))
        if color and color != self.color:
            self.color = color
            self.canvas.itemconfigure(self.fill, fill=color)
        if frac != self._frac:
            self._frac = frac
            fw = int(self.w * frac)
            self.canvas.coords(self.fill, self.x, self.y, self.x + fw, self.y + self.h)
            self.canvas.coords(self.shine, self.x, self.y, self.x + fw, self.y + max(1, self.h // 4))

    def move_to(self, x, y):
        dx, dy = x - self.x, y - self.y
        if dx or dy:
            for item in (self.border, self.back, self.fill, self.shine):
                self.canvas.move(item, dx, dy)
            self.x, self.y = x, y

    def visible(self, flag):
        state = "normal" if flag else "hidden"
        for item in (self.border, self.back, self.fill, self.shine):
            self.canvas.itemconfigure(item, state=state)


class MenuItem:
    def __init__(self, label, action=None, enabled=True, hint=""):
        self.label = label
        self.action = action
        self.enabled = enabled
        self.hint = hint


class Menu:
    """A vertical list of options driven by keyboard (W/S/arrows + Enter) or mouse."""

    def __init__(self, scene, x, y, items, spacing=40, scale=3, anchor="nw",
                 color=C.UI_TEXT, highlight=C.UI_GOLD, on_move=None, tags=None):
        self.scene = scene
        self.items = items
        self.x, self.y = x, y
        self.spacing = spacing
        self.anchor = anchor
        self.color = color
        self.highlight = highlight
        self.index = next((i for i, it in enumerate(items) if it.enabled), 0)
        self.on_move = on_move
        tags = tags or scene.tags()
        self.bar = scene.canvas.create_image(0, 0, anchor="nw", tags=tags)   # under the text
        self.texts = []
        for i, item in enumerate(items):
            self.texts.append(Text(scene.canvas, tags, x, y + i * spacing, item.label, color,
                                   scale, anchor))
        self.cursor = Text(scene.canvas, tags, 0, 0, ">", highlight, scale, "nw")
        self.refresh()

    def set_label(self, index, label):
        self.items[index].label = label
        self.refresh()

    def _bounds(self, i):
        t = self.texts[i]
        w, h = t.size()
        x = t.x - (w // 2 if self.anchor in ("n", "center") else 0)
        return x, t.y, w, h

    def refresh(self):
        for i, (item, text) in enumerate(zip(self.items, self.texts)):
            if not item.enabled:
                col = C.UI_DIM
            elif i == self.index:
                col = self.highlight
            else:
                col = self.color
            text.set(item.label, col)
        x, y, _w, h = self._bounds(self.index)
        self.cursor.move_to(x - self.cursor.scale * 8, y)
        # highlight band: as wide as the widest item, so it doesn't jump around
        widest = max(self._bounds(i)[2] for i in range(len(self.items)))
        pad = self.cursor.scale * 4
        if self.anchor in ("n", "center"):
            bx = self.texts[self.index].x - widest // 2 - self.cursor.scale * 8 - pad
        else:
            bx = self.texts[self.index].x - self.cursor.scale * 8 - pad
        bw = widest + self.cursor.scale * 8 + pad * 3
        self.scene.canvas.itemconfigure(self.bar, image=bar_image(bw, h + 6))
        self.scene.canvas.coords(self.bar, bx, y - 4)

    def destroy(self):
        for t in self.texts + [self.cursor]:
            self.scene.canvas.delete(t.item)
        self.scene.canvas.delete(self.bar)

    def move(self, step):
        n = len(self.items)
        for _ in range(n):
            self.index = (self.index + step) % n
            if self.items[self.index].enabled:
                break
        self.refresh()
        self.scene.audio.sfx("menu_move")
        if self.on_move:
            self.on_move(self.index)

    def update(self):
        """Handle input. Returns the chosen MenuItem (after running its action) or None."""
        inp = self.scene.input
        if inp.typed_any("up", "w"):
            self.move(-1)
        elif inp.typed_any("down", "s"):
            self.move(1)
        if inp.mouse_moved or inp.mouse_hit(1):
            for i in range(len(self.items)):
                x, y, w, h = self._bounds(i)
                if x - 30 <= inp.mouse_x <= x + w + 10 and y - 4 <= inp.mouse_y <= y + h + 4:
                    if i != self.index and self.items[i].enabled:
                        self.index = i
                        self.refresh()
                        self.scene.audio.sfx("menu_move")
                        if self.on_move:
                            self.on_move(i)
                    if inp.mouse_hit(1) and self.items[i].enabled:
                        return self.activate()
        if inp.hit("return", "space", "kp_enter"):
            return self.activate()
        return None

    def activate(self):
        item = self.items[self.index]
        if not item.enabled:
            return None
        self.scene.audio.sfx("menu_select")
        if item.action:
            item.action()
        return item
