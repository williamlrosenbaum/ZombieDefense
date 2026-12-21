// The JavaScript half of tkweb.py: keeps the canvas items the game created, in stacking
// order, and paints them on an HTML canvas. Items are updated by a list of numbers that
// Python sends once per frame (op codes match the ones at the top of tkweb.py).

const [CREATE, COORDS, IMAGE, STATE, FILL, OUTLINE, WIDTH, ALPHA, ARROW, DELETE, DELETE_TAG, MOVE,
  MOVE_TAG, LOWER, RAISE, FREE_IMAGE, ANCHOR] = Array.from({ length: 17 }, (_, i) => i + 1);
const KIND_IMAGE = 0, KIND_RECT = 1, KIND_OVAL = 2, KIND_LINE = 3;
// how far left/up of the anchor point the picture starts, as a share of its size
const ANCHOR_X = [0.5, 0, 0.5, 1, 0, 1, 0, 0.5, 1];
const ANCHOR_Y = [0.5, 0, 0, 0, 0.5, 0.5, 1, 1, 1];

export class TkCanvas {
  constructor(el) {
    this.el = el;
    this.ctx = el.getContext("2d", { alpha: false });
    this.ctx.imageSmoothingEnabled = false;
    this.items = new Map();
    this.tags = new Map();              // tag -> Set of items
    this.images = new Map();            // id -> {src, sx, sy, w, h, scale}
    this.colors = new Map([[-1, null]]);
    // stacking order: a linked list between two end markers, so moving an item is instant
    this.bottom = { prev: null, next: null };
    this.top = { prev: this.bottom, next: null };
    this.bottom.next = this.top;
    this.drawn = 0;
  }

  // ---------------------------------------------------------------- images
  addSheetImage(id, src, sx, sy, w, h, scale) {
    this.images.set(id, { src, sx, sy, w, h, scale });
  }

  addPixels(id, w, h, bytes, scale) {
    const c = new OffscreenCanvas(w, h);
    c.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(bytes), w, h), 0, 0);
    this.images.set(id, { src: c, sx: 0, sy: 0, w, h, scale });
  }

  // ---------------------------------------------------------------- items
  color(n) {
    let c = this.colors.get(n);
    if (c === undefined) {
      c = "#" + n.toString(16).padStart(6, "0");
      this.colors.set(n, c);
    }
    return c;
  }

  unlink(it) {
    it.prev.next = it.next;
    it.next.prev = it.prev;
  }

  linkBefore(it, ref) {
    it.prev = ref.prev;
    it.next = ref;
    ref.prev.next = it;
    ref.prev = it;
  }

  remove(it) {
    this.unlink(it);
    this.items.delete(it.id);
    for (const t of it.tags) this.tags.get(t)?.delete(it);
  }

  move(it, dx, dy) {
    const c = it.c;
    for (let i = 0; i < c.length; i += 2) { c[i] += dx; c[i + 1] += dy; }
  }

  apply(a) {
    const n = a.length, items = this.items;
    let i = 0;
    while (i < n) {
      const op = a[i++];
      if (op === FREE_IMAGE) { this.images.delete(a[i++]); continue; }
      if (op === DELETE_TAG) {
        const t = a[i++], set = this.tags.get(t);
        if (set) { for (const it of [...set]) this.remove(it); this.tags.delete(t); }
        continue;
      }
      if (op === MOVE_TAG) {
        const set = this.tags.get(a[i++]), dx = a[i++], dy = a[i++];
        if (set) for (const it of set) this.move(it, dx, dy);
        continue;
      }
      const id = a[i++];
      if (op === CREATE) {
        const it = { id, kind: a[i++], tags: [], c: [0, 0], img: 0, shown: true, fill: null,
          outline: null, width: 1, alpha: 1, arrow: false, anchor: 0, prev: null, next: null };
        for (let k = a[i++]; k > 0; k--) {
          const t = a[i++];
          it.tags.push(t);
          if (!this.tags.has(t)) this.tags.set(t, new Set());
          this.tags.get(t).add(it);
        }
        items.set(id, it);
        this.linkBefore(it, this.top);
        continue;
      }
      const it = items.get(id);         // may be gone already: like Tk, quietly ignore it
      switch (op) {
        case COORDS: {
          const m = a[i++];
          if (it) {
            if (it.c.length !== m) it.c = new Array(m);
            for (let k = 0; k < m; k++) it.c[k] = a[i + k];
          }
          i += m;
          break;
        }
        case IMAGE: if (it) it.img = a[i]; i++; break;
        case STATE: if (it) it.shown = a[i] === 1; i++; break;
        case FILL: if (it) it.fill = this.color(a[i]); i++; break;
        case OUTLINE: if (it) it.outline = this.color(a[i]); i++; break;
        case WIDTH: if (it) it.width = a[i]; i++; break;
        case ALPHA: if (it) it.alpha = a[i]; i++; break;
        case ANCHOR: if (it) it.anchor = a[i]; i++; break;
        case ARROW: if (it) it.arrow = a[i] === 1; i++; break;
        case DELETE: if (it) this.remove(it); break;
        case MOVE: if (it) this.move(it, a[i], a[i + 1]); i += 2; break;
        case LOWER: {
          const ref = a[i++] ? items.get(a[i - 1]) : this.bottom.next;
          if (it && ref && ref !== it) { this.unlink(it); this.linkBefore(it, ref); }
          break;
        }
        case RAISE: {
          const above = a[i++] ? items.get(a[i - 1]) : this.top.prev;
          if (it && above && above !== it) { this.unlink(it); this.linkBefore(it, above.next); }
          break;
        }
        default: throw new Error("bad drawing op " + op + " at " + i);
      }
    }
  }

  // ---------------------------------------------------------------- painting
  draw() {
    const g = this.ctx, W = this.el.width, H = this.el.height, round = Math.round;
    let drawn = 0;
    g.fillStyle = "#000";
    g.fillRect(0, 0, W, H);
    for (let it = this.bottom.next; it !== this.top; it = it.next) {
      if (!it.shown) continue;
      const c = it.c;
      if (it.kind === KIND_IMAGE) {
        const im = this.images.get(it.img);
        if (!im) continue;
        const w = im.w * im.scale, h = im.h * im.scale;
        const x = round(c[0]) - ((w * ANCHOR_X[it.anchor]) | 0);
        const y = round(c[1]) - ((h * ANCHOR_Y[it.anchor]) | 0);
        if (x >= W || y >= H || x + w <= 0 || y + h <= 0) continue;
        g.drawImage(im.src, im.sx, im.sy, im.w, im.h, x, y, w, h);
        drawn++;
        continue;
      }
      if (!it.fill && !it.outline) continue;
      if (it.alpha !== 1) g.globalAlpha = it.alpha;
      if (it.kind === KIND_LINE) this.line(g, it, c);
      else {
        const x0 = round(Math.min(c[0], c[2])), y0 = round(Math.min(c[1], c[3]));
        const w = Math.max(1, round(Math.max(c[0], c[2])) - x0);
        const h = Math.max(1, round(Math.max(c[1], c[3])) - y0);
        if (x0 < W && y0 < H && x0 + w > 0 && y0 + h > 0) {
          const o = it.width % 2 ? 0.5 : 0;
          if (it.kind === KIND_RECT) {
            if (it.fill) { g.fillStyle = it.fill; g.fillRect(x0, y0, w, h); }
            if (it.outline) {
              g.strokeStyle = it.outline;
              g.lineWidth = it.width;
              g.strokeRect(x0 + o, y0 + o, w, h);
            }
          } else {
            g.beginPath();
            g.ellipse(x0 + w / 2, y0 + h / 2, w / 2, h / 2, 0, 0, 6.2832);
            if (it.fill) { g.fillStyle = it.fill; g.fill(); }
            if (it.outline) { g.strokeStyle = it.outline; g.lineWidth = it.width; g.stroke(); }
          }
          drawn++;
        }
      }
      if (it.alpha !== 1) g.globalAlpha = 1;
    }
    this.drawn = drawn;
  }

  line(g, it, c) {
    if (!it.fill) return;
    const o = it.width % 2 ? 0.5 : 0, n = c.length;
    let ex = c[n - 2], ey = c[n - 1];
    g.strokeStyle = it.fill;
    g.lineWidth = it.width;
    if (it.arrow) {                     // an arrow head at the end, 14 long and 6 to each side
      const a = Math.atan2(ey - c[n - 3], ex - c[n - 4]), ca = Math.cos(a), sa = Math.sin(a);
      const half = 6 + it.width / 2;
      g.fillStyle = it.fill;
      g.beginPath();
      g.moveTo(ex, ey);
      g.lineTo(ex - ca * 14 - sa * half, ey - sa * 14 + ca * half);
      g.lineTo(ex - ca * 12, ey - sa * 12);
      g.lineTo(ex - ca * 14 + sa * half, ey - sa * 14 - ca * half);
      g.fill();
      ex -= ca * 11; ey -= sa * 11;
    }
    g.beginPath();
    g.moveTo(c[0] + o, c[1] + o);
    for (let k = 2; k < n - 2; k += 2) g.lineTo(c[k] + o, c[k + 1] + o);
    g.lineTo(ex + o, ey + o);
    g.stroke();
  }
}
