// A city going up: the land floats up from below, and what stands on it comes down onto it. The app's Build tab and the
// landing page both put their cities up with this. It's a plain script, not a module, so both can load it as it is.
//
// A city here is ``{width, height, pictures, items}``, in pixels: ``pictures``, each piece's ``[x, y, width, height]`` on
// the sheet, and ``items`` in drawing order, ``[when, land, parts]``: how much of the city stands before it does, 0 to 1,
// and two flat lists of ``picture, x, y``, its land and what stands on it from the bottom up.

"use strict";

/** How an item lands, in ms and pixels. */
const LANDING = {
  rise: 620, deep: 70,             // the land: how long it takes to float up, and from how far below
  late: 200, fall: 520, high: 260, // what stands on it: how long after, its fall, and from how high
  storey: 55,                      // each storey of a building lands this long after the one under it
};

/** How a city follows its build. */
const FOLLOWING = {
  follow: 900,    // how smoothly: about how long it takes to catch up (ms); 0 to be exactly as far along
  early: 0.05,    // it aims to stand this much of the build early, as it's always a little behind
  finish: 1100,   // how long what's left takes once the build is done
};

/** Draw an item ``t`` ms after it started to land: ``draw(list, i, down, alpha)`` for each picture there is to see, at
 *  ``i`` in its land or its parts, ``down`` pixels below its place. The first ``skip`` numbers of the two lists, land
 *  first, are left out. */
function drawLanding([, land, parts], t, landing, draw, skip = 0) {
  const up = Math.min(1, t / landing.rise);
  for (let i = skip; i < land.length; i += 3) draw(land, i, landing.deep * (1 - up) ** 2.4, Math.min(1, up * 2.5));
  for (let i = Math.max(0, skip - land.length); i < parts.length; i += 3) {
    const down = Math.min(1, (t - landing.late - i / 3 * landing.storey) / landing.fall);
    if (down <= 0) break;
    draw(parts, i, -landing.high * (1 - down) ** 2.4, Math.min(1, down * 4));
  }
}

/** The sheet of pictures at ``url``, as a bitmap the graphics card keeps: drawn from the image itself, a city holds up
 *  the page. The last two asked for are kept. */
const sheets = new Map();
function loadSheet(url) {
  if (sheets.has(url)) return sheets.get(url);
  const sheet = fetch(url).then((answer) => {
    if (!answer.ok) throw new Error(`${url}: ${answer.status}`);
    return answer.blob();
  }).then((blob) => createImageBitmap(blob));
  sheets.set(url, sheet);
  if (sheets.size > 2) sheets.delete(sheets.keys().next().value);
  sheet.catch(() => sheets.delete(url));
  return sheet;
}

/** Take ``element`` off the page and give back the memory of its canvases now, not whenever the browser gets to it. A
 *  big city's are some 100 MB. */
function discard(element) {
  for (const canvas of element.querySelectorAll("canvas")) canvas.width = canvas.height = 0;
  element.remove();
}

const COLUMN = 8;   // how wide a column CityScene.settle() looks at, in pixels

/** A city going up as far along as ``progress()`` is, 0 to 1, in ``element``. Two canvases share the picture's size:
 *  what has landed stays on one, and only what's moving is drawn again, on the other, so a big city costs no more a
 *  frame than a small one. */
class CityScene {
  constructor({ width, height, land, pictures, items }, sheet, progress, options = {}) {
    Object.assign(this, { width, height, land, pictures, items, sheet, progress });
    this.landing = options.landing ?? LANDING;
    this.following = { ...FOLLOWING, ...options.following };
    this.element = document.createElement("div");
    this.element.className = "city-scene";
    this.finished = new Promise((resolve) => { this.resolve = resolve; });
    [this.landed, this.moving] = [0, 1].map(() => {
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      this.element.append(canvas);
      return canvas.getContext("2d");
    });
    this.byTurn = items.map((_item, index) => index).sort((a, b) => items[a][0] - items[b][0]);
    this.begun = new Array(items.length).fill(null);   // when each started to land
    this.turn = 0;      // how many have started, in byTurn
    this.latest = -1;   // the last of those in drawing order
    this.settled = 0;   // how many, from the first in drawing order, are wholly on the landed canvas
    this.placed = new Uint32Array(items.length);   // how much of each is: a count of its two lists' numbers, land first
    this.low = new Float64Array(Math.ceil(width / COLUMN) + 1);   // see settle()
    this.shown = 0;     // how far along the city is, 0 to 1
    this.from = options.from ?? progress();
    this.dirty = null;
    this.last = null;
    this.stopped = false;
    this.still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    requestAnimationFrame((now) => this.frame(now));
  }

  /** The build is done: land what's left. Resolves once the whole city stands. */
  finish() {
    this.done = true;
    return this.finished;
  }

  /** Leave it as it is: the build failed, or something else is on show. */
  stop() {
    this.stopped = true;
    this.resolve();
  }

  /** Off show for good. */
  dispose() {
    this.stop();
    discard(this.element);
  }

  frame(now) {
    if (this.stopped) return;
    const { follow, early, finish } = this.following;
    const dt = Math.min(100, now - (this.last ?? now));   // a hidden window's long gap isn't one big step
    this.last = now;
    if (this.done) this.shown = Math.min(1, this.shown + Math.max(dt / finish, (1 - this.shown) * dt / 400));
    else {
      const target = Math.min(1, Math.max(0, (this.progress() - this.from) / Math.max(0.01, 1 - early - this.from)));
      this.shown += Math.max(0, target - this.shown) * (follow ? Math.min(1, dt / follow) : 1);
    }
    while (this.turn < this.byTurn.length && this.items[this.byTurn[this.turn]][0] <= this.shown) {
      const index = this.byTurn[this.turn++];
      this.begun[index] = now;
      this.latest = Math.max(this.latest, index);
    }
    this.draw(now);
    if (this.settled === this.items.length) this.stop();
    else requestAnimationFrame((next) => this.frame(next));
  }

  /** Move what has landed of an item to the landed canvas, from the ground up, as far as nothing behind it that's still
   *  to land could be seen over it. ``low`` has how far down the picture that reaches, by columns; what's left of this
   *  item is added to it. Without this, a tall tower would hold up everything in front of it, to be drawn every frame. */
  settle(index, t) {
    const { items, placed, pictures, low, landing } = this;
    const [, land, parts] = items[index];
    const { rise, deep, late, fall, storey } = landing;
    const all = land.length + parts.length;
    let settling = true;
    for (let n = placed[index]; n < all; n += 3) {
      const isLand = n < land.length;
      const list = isLand ? land : parts;
      const i = isLand ? n : n - land.length;
      const [, , w, h] = pictures[list[i]];
      const y = list[i + 2];
      const first = Math.max(0, Math.floor(list[i + 1] / COLUMN));
      const last = Math.min(low.length - 1, Math.floor((list[i + 1] + w - 1) / COLUMN));
      settling &&= t >= (isLand ? rise : late + i / 3 * storey + fall);
      for (let column = first; settling && column <= last; column++) settling = low[column] <= y;
      if (settling) {
        this.put(this.landed, list, i, 0);
        placed[index] = n + 3;
      } else {
        const bottom = y + h + (isLand ? deep : 0);   // land comes from below
        for (let column = first; column <= last; column++) low[column] = Math.max(low[column], bottom);
      }
    }
    return placed[index] === all;
  }

  draw(now) {
    const { items, begun, placed } = this;
    const since = (index) => begun[index] === null ? -1 : this.still ? Infinity : now - begun[index];
    this.low.fill(-Infinity);
    const last = this.latest;
    for (let index = this.settled; index <= last; index++) {
      const whole = this.settle(index, since(index));
      if (whole && index === this.settled) this.settled++;
    }
    if (this.dirty) this.moving.clearRect(...this.dirty);
    this.box = null;
    const put = (list, i, down, alpha) => {
      this.moving.globalAlpha = alpha;
      this.put(this.moving, list, i, down);
    };
    for (let index = this.settled; index <= last; index++) {
      if (begun[index] !== null) drawLanding(items[index], since(index), this.landing, put, placed[index]);
    }
    this.moving.globalAlpha = 1;
    this.dirty = this.box && [this.box[0], this.box[1], this.box[2] - this.box[0], this.box[3] - this.box[1]];
  }

  /** Draw one ``picture, x, y`` of a list, ``down`` pixels below its place. */
  put(context, list, i, down) {
    const [sx, sy, w, h] = this.pictures[list[i]];
    const x = list[i + 1];
    const y = list[i + 2] + Math.round(down);
    context.drawImage(this.sheet, sx, sy, w, h, x, y, w, h);
    if (context !== this.moving) return;
    const box = this.box ??= [x, y, x + w, y + h];
    box[0] = Math.min(box[0], x);
    box[1] = Math.min(box[1], y);
    box[2] = Math.max(box[2], x + w);
    box[3] = Math.max(box[3], y + h);
  }
}
