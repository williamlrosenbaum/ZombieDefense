"""A stand-in for the small part of tkinter that Zombie Defense uses, for the browser.

The game keeps thinking it talks to a Tk canvas. Every canvas call is turned into a few
numbers in one list; once per frame the list goes to JavaScript in a single call, where
tkcanvas.js keeps the items and paints them on an HTML canvas. (Crossing from Python to
JavaScript is slow, so doing it once per frame instead of hundreds of times matters.)

Used as:  sys.modules["tkinter"] = tkweb   before the game is imported.
Without a bridge (plain Python on the PC) nothing is drawn; the build script uses that
to bake the sprites.
"""
import time
import types
from array import array

TkVersion = 8.6
TclError = type("TclError", (Exception,), {})

# op codes, shared with tkcanvas.js
(CREATE, COORDS, IMAGE, STATE, FILL, OUTLINE, WIDTH, ALPHA, ARROW, DELETE, DELETE_TAG, MOVE,
 MOVE_TAG, LOWER, RAISE, FREE_IMAGE, ANCHOR) = range(1, 18)
KIND = {"image": 0, "rect": 1, "oval": 2, "line": 3}
ANCHORS = {"center": 0, "nw": 1, "n": 2, "ne": 3, "w": 4, "e": 5, "sw": 6, "s": 7, "se": 8}
STIPPLE = {"": 1.0, "gray75": 0.75, "gray50": 0.5, "gray25": 0.25, "gray12": 0.125}

bridge = None                   # JavaScript side: flush(ops), image(...), error(text)
_ops = []
_colors = {"": -1, None: -1, "black": 0, "white": 0xFFFFFF}
_tags = {}


def _color(c):
    v = _colors.get(c)
    if v is None:
        v = _colors[c] = int(c[1:7], 16)
    return v


def _tag(name):
    t = _tags.get(name)
    if t is None:
        t = _tags[name] = len(_tags) + 1
    return t


# ---------------------------------------------------------------- images
class PhotoImage:
    """A picture that lives on the JavaScript side. Pixels are kept at 1x plus a zoom."""
    _next = 1

    def __init__(self, w=0, h=0, data=None, scale=1, baked_id=None):
        self.w, self.h, self.scale = w, h, scale
        self.rgba = None
        if baked_id is not None:
            self.id = baked_id              # already registered from the sprite sheets
            self.baked = True
            return
        self.baked = False
        self.id = PhotoImage._next
        PhotoImage._next += 1
        if bridge is None:
            self.rgba = bytes(data)         # build script: keep the pixels
        else:
            bridge.image(self.id, w, h, data, scale)

    def width(self):
        return self.w * self.scale

    def height(self):
        return self.h * self.scale

    def __del__(self):
        if bridge is not None and not self.baked:
            _ops.extend((FREE_IMAGE, self.id))


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, master=None, **_kw):
        self._id = 0
        self._bind = {}

    # window things the game asks for that mean nothing here
    def pack(self, **_kw):
        pass

    def focus_set(self):
        pass

    def bind(self, sequence, fn):
        _handlers[sequence] = fn

    # ------------------------------------------------------------ create
    def _create(self, kind, coords, kw):
        self._id = item = self._id + 1
        tags = kw.pop("tags", ())
        if isinstance(tags, str):
            tags = (tags,)
        _ops.extend((CREATE, item, KIND[kind], len(tags)))
        for t in tags:
            _ops.append(_tag(t))
        self.coords(item, *coords)
        if kind in ("rect", "oval"):
            kw.setdefault("outline", "black")
        elif kind == "line":
            kw.setdefault("fill", "black")
        self.itemconfigure(item, **kw)
        return item

    def create_image(self, *coords, **kw):
        return self._create("image", coords, kw)

    def create_rectangle(self, *coords, **kw):
        return self._create("rect", coords, kw)

    def create_oval(self, *coords, **kw):
        return self._create("oval", coords, kw)

    def create_line(self, *coords, **kw):
        return self._create("line", coords, kw)

    # ------------------------------------------------------------ change
    def itemconfigure(self, item, **kw):
        add = _ops.extend
        for k, v in kw.items():
            if k == "image":
                add((IMAGE, item, v.id if v else 0))
            elif k == "state":
                add((STATE, item, 0 if v == "hidden" else 1))
            elif k == "fill":
                add((FILL, item, _color(v)))
            elif k == "outline":
                add((OUTLINE, item, _color(v)))
            elif k == "width":
                add((WIDTH, item, v))
            elif k == "stipple":
                add((ALPHA, item, STIPPLE[v]))
            elif k == "anchor":
                add((ANCHOR, item, ANCHORS[v]))
            elif k == "arrow":
                add((ARROW, item, 1 if v == "last" else 0))
            elif k == "arrowshape":
                pass                        # drawn in the one shape the game uses
            else:
                raise TclError("web canvas: unknown option " + k)

    itemconfig = itemconfigure

    def coords(self, item, *c):
        if len(c) == 1:
            c = c[0]
        _ops.append(COORDS)
        _ops.append(item)
        _ops.append(len(c))
        _ops.extend(c)

    def move(self, target, dx, dy):
        if isinstance(target, str):
            _ops.extend((MOVE_TAG, _tag(target), dx, dy))
        else:
            _ops.extend((MOVE, target, dx, dy))

    def delete(self, target):
        if isinstance(target, str):
            _ops.extend((DELETE_TAG, _tag(target)))
        else:
            _ops.extend((DELETE, target))

    def tag_lower(self, item, below=0):
        _ops.extend((LOWER, item, below))

    def tag_raise(self, item, above=0):
        _ops.extend((RAISE, item, above))


# ---------------------------------------------------------------- the window
_handlers = {}
_after = []                     # callbacks waiting for the next frame


class Tk:
    def bind(self, sequence, fn):
        _handlers[sequence] = fn

    def after(self, _ms, fn):
        _after.append(fn)       # the browser's own frame timer sets the pace

    def winfo_screenwidth(self):
        return 1024

    winfo_screenheight = winfo_screenwidth

    def _nothing(self, *_a, **_kw):
        pass

    title = resizable = configure = geometry = protocol = lift = attributes = _nothing
    focus_force = mainloop = destroy = _nothing


messagebox = types.SimpleNamespace(
    showerror=lambda title, text: bridge.error(text) if bridge is not None else print(text))


# ---------------------------------------------------------------- called by the page
class _Event:
    __slots__ = ("keysym", "x", "y", "num", "delta")


def event(sequence, keysym="", x=0, y=0, num=0, delta=0):
    fn = _handlers.get(sequence)
    if fn:
        e = _Event()
        e.keysym, e.x, e.y, e.num, e.delta = keysym, x, y, num, delta
        fn(e)


def flush():
    """Hand this frame's drawing changes to JavaScript in one go."""
    if _ops:
        if bridge is not None:
            bridge.flush(array("d", _ops))
        _ops.clear()


def pump():
    """One browser frame: run the game's waiting callbacks, then send the drawing.
    Returns the milliseconds spent in Python."""
    t = time.perf_counter()
    due = _after[:]
    _after.clear()
    for fn in due:
        fn()
    flush()
    return (time.perf_counter() - t) * 1000.0
