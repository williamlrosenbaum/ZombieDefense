"""Drawing, for a game that runs on the server.

The game keeps thinking it talks to a Tk canvas. This one remembers every item, and works out
what changed since the last update, so each browser only gets the changes. Somebody who joins or
comes back gets the whole picture. The op codes are the ones in web/tkweb.py, and the browser
applies them with the same web/tkcanvas.js as the one-player game."""
import json
import struct
import zlib

import tkweb
from tkweb import (ALPHA, ANCHOR, ANCHORS, ARROW, CREATE, DELETE, FILL, IMAGE, KIND, LOWER, OUTLINE,
                   STATE, STIPPLE, WIDTH, _color)

START = {IMAGE: 0, STATE: 1, FILL: -1, OUTLINE: -1, WIDTH: 1, ALPHA: 1.0, ARROW: 0, ANCHOR: 0}


class Pictures:
    """The pictures made while playing (words, HUD parts). tkweb hands their pixels over here.
    The sprites are not in it: every browser already has those from the sheets."""

    def __init__(self):
        self.packed = {}                # id -> the message that carries it
        self.gone = []                  # ids nothing uses any more

    def image(self, pid, w, h, data, scale):
        self.packed[pid] = struct.pack("<IHHH", pid, w, h, scale) + zlib.compress(bytes(data), 6)

    def collect(self):
        """tkweb notes every picture Python has thrown away in its own list."""
        ops = tkweb._ops
        for pid in ops[1::2]:
            if self.packed.pop(pid, None):
                self.gone.append(pid)
        ops.clear()
        gone, self.gone = self.gone, []
        return gone


class Item:
    __slots__ = ("id", "kind", "tags", "coords", "props", "sent", "sent_coords", "below")

    def __init__(self, item_id, kind, tags):
        self.id, self.kind, self.tags = item_id, kind, tags
        self.coords = (0, 0)
        self.props = dict(START)
        self.sent = None                # the props the browsers have; None: they don't have it yet
        self.sent_coords = None
        self.below = 0


class NetCanvas:
    """`first_id` keeps the items of the shared world and of each player's own screen apart."""

    def __init__(self, first_id=0):
        self._id = first_id
        self.items = {}
        self.tagged = {}
        self.changed = {}               # items to look at for the next update, oldest first
        self.deleted = []

    # ------------------------------------------------------------ what the game calls
    def _create(self, kind, coords, kw):
        self._id += 1
        tags = kw.pop("tags", ())
        tags = (tags,) if isinstance(tags, str) else tuple(tags)
        it = self.items[self._id] = Item(self._id, KIND[kind], tags)
        for t in tags:
            self.tagged.setdefault(t, set()).add(it.id)
        it.coords = coords
        if kind in ("rect", "oval"):
            kw.setdefault("outline", "black")
        elif kind == "line":
            kw.setdefault("fill", "black")
        self.changed[it.id] = it
        self.itemconfigure(it.id, **kw)
        return it.id

    def create_image(self, *coords, **kw):
        return self._create("image", coords, kw)

    def create_rectangle(self, *coords, **kw):
        return self._create("rect", coords, kw)

    def create_oval(self, *coords, **kw):
        return self._create("oval", coords, kw)

    def create_line(self, *coords, **kw):
        return self._create("line", coords, kw)

    def itemconfigure(self, item, **kw):
        it = self.items.get(item)
        if it is None:
            return
        p = it.props
        for k, v in kw.items():
            if k == "image":
                p[IMAGE] = v.id if v else 0
            elif k == "state":
                p[STATE] = 0 if v == "hidden" else 1
            elif k == "fill":
                p[FILL] = _color(v)
            elif k == "outline":
                p[OUTLINE] = _color(v)
            elif k == "width":
                p[WIDTH] = v
            elif k == "stipple":
                p[ALPHA] = STIPPLE[v]
            elif k == "anchor":
                p[ANCHOR] = ANCHORS[v]
            elif k == "arrow":
                p[ARROW] = 1 if v == "last" else 0
        self.changed[item] = it

    itemconfig = itemconfigure

    def coords(self, item, *c):
        it = self.items.get(item)
        if it is not None:
            it.coords = c[0] if len(c) == 1 else c
            self.changed[item] = it

    def move(self, target, dx, dy):
        for item in list(self.tagged.get(target, ())) if isinstance(target, str) else [target]:
            it = self.items.get(item)
            if it is not None:
                it.coords = [v + (dy if i % 2 else dx) for i, v in enumerate(it.coords)]
                self.changed[item] = it

    def delete(self, target):
        for item in list(self.tagged.get(target, ())) if isinstance(target, str) else [target]:
            it = self.items.pop(item, None)
            if it is None:
                continue
            self.changed.pop(item, None)
            for t in it.tags:
                self.tagged[t].discard(item)
                if not self.tagged[t]:
                    del self.tagged[t]
            if it.sent is not None:
                self.deleted.append(item)

    def tag_lower(self, item, below=0):
        """The game only does this right after making an item, to put it in its layer. The layers'
        own markers stay for the whole game, so remembering which one is enough."""
        it = self.items[item]
        if it.sent is not None:
            raise ValueError("only a new item can change its layer")
        it.below = below

    # ------------------------------------------------------------ what the browsers get
    def update(self):
        """-> (drawing ops, moves, pictures used): everything since the last call."""
        ops, moves, pictures = [], [], set()
        for item in self.deleted:
            ops += (DELETE, item)
        self.deleted.clear()
        for it in self.changed.values():
            self._describe(it, it.sent, it.sent_coords, ops, moves, pictures)
            it.sent = dict(it.props)
            it.sent_coords = _whole(it.coords)
        self.changed.clear()
        return ops, moves, pictures

    def everything(self):
        """The same for a browser that has nothing yet. Call it right after update(). Items were
        added to their layers in this order, so adding them again gives the same picture."""
        ops, moves, pictures = [], [], set()
        for it in self.items.values():
            self._describe(it, None, None, ops, moves, pictures)
        return ops, moves, pictures

    @staticmethod
    def _describe(it, had, had_coords, ops, moves, pictures):
        if had is None:
            ops += (CREATE, it.id, it.kind, 0)
            if it.below:
                ops += (LOWER, it.id, it.below)
            had = START
        for op, value in it.props.items():
            if value != had[op]:
                ops += (op, it.id, value)
        pictures.add(it.props[IMAGE])
        coords = _whole(it.coords)
        if coords != had_coords:
            moves += (it.id, len(coords), *coords)


def _whole(coords):
    return [round(v) for v in coords]


def message(**parts):
    return json.dumps({k: v for k, v in parts.items() if v or v == 0}, separators=(",", ":"))
