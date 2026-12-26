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
 *  ``i`` in its land or its parts, ``down`` pixels below its place. */
function drawLanding([, land, parts], t, landing, draw) {
  const up = Math.min(1, t / landing.rise);
  for (let i = 0; i < land.length; i += 3) draw(land, i, landing.deep * (1 - up) ** 2.4, Math.min(1, up * 2.5));
  for (let i = 0; i < parts.length; i += 3) {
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
    this.settled = 0;   // how many are on the landed canvas, in drawing order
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
      this.begun[this.byTurn[this.turn++]] = now;
    }
    this.draw(now);
    if (this.settled === this.items.length) this.stop();
    else requestAnimationFrame((next) => this.frame(next));
  }

  /** How long an item takes to land, from the start of its land to the last of its storeys. */
  time([, , parts]) {
    const { rise, late, fall, storey } = this.landing;
    return this.still ? 0 : Math.max(rise, parts.length ? late + fall + parts.length / 3 * storey : 0);
  }

  draw(now) {
    const { items, begun } = this;
    // Settle what has landed, in drawing order: nothing may settle over something behind it that's still to come.
    while (this.settled < items.length && begun[this.settled] !== null && now - begun[this.settled] >= this.time(items[this.settled])) {
      const [, land, parts] = items[this.settled++];
      for (const list of [land, parts]) for (let i = 0; i < list.length; i += 3) this.put(this.landed, list, i, 0);
    }
    if (this.dirty) this.moving.clearRect(...this.dirty);
    this.box = null;
    const put = (list, i, down, alpha) => {
      this.moving.globalAlpha = alpha;
      this.put(this.moving, list, i, down);
    };
    for (let index = this.settled, left = this.turn - this.settled; index < items.length && left > 0; index++) {
      if (begun[index] === null) continue;
      left--;
      drawLanding(items[index], this.still ? Infinity : now - begun[index], this.landing, put);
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
