// A city, as a plan and as it's built. The plan is in black and white, and nothing in it moves: its streets or the
// whole city, whichever the user is looking at (viewer.css). Built, it goes up in colour from an empty sky, as far
// along as the build is: the land floats up from the far corner to the near one, and what stands on it comes down onto
// it. The pieces and where each goes are the build's own (citygen.core.city_scene), at the scale and place of the
// city's render, which takes over at the end unnoticed.
//
// Two canvases share the picture's size: what has landed stays on one, and only what's moving is drawn again, on the
// other, so a big city costs no more a frame than a small one.

"use strict";

const SCENE = {
  rise: 620, deep: 70,             // the land: how long it takes to float up (ms), and from how far below (px)
  late: 200, fall: 520, high: 260, // what stands on it: how long after, its fall, and from how high
  storey: 55,                      // each storey of a building lands this long after the one under it
  follow: 900,                     // how smoothly the city follows the build: about how long it takes to catch up
  early: 0.05,                     // it aims to stand this much of the build early, as it's always a little behind
  finish: 1100,                    // how long what's left takes once the build is done
};

class CityScene {
  /** ``progress()`` is how far the build is, 0 to 1; without it, it's only a plan. */
  constructor({ width, height, pictures, items }, sheet, progress = null) {
    Object.assign(this, { width, height, pictures, items, sheet, progress });
    this.element = document.createElement("div");
    this.element.className = "scene";
    this.finished = new Promise((resolve) => { this.resolve = resolve; });
    if (!progress) {
      this.element.append(this.plan("streets"), this.plan());
      this.stop();
      return;
    }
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
    this.shown = 0;     // how far along the city is, 0 to 1, following the build
    this.from = progress();
    this.dirty = null;
    this.last = null;
    this.stopped = false;
    this.still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    requestAnimationFrame((now) => this.frame(now));
  }

  /** The ``city`` in black and white, or only its ``streets`` and land. It's drawn once and for all, so zooming and dragging it is light. */
  plan(of = "city") {
    const [colour, grey] = [0, 1].map(() => Object.assign(document.createElement("canvas"), { width: this.width, height: this.height }));
    const context = colour.getContext("2d");
    for (const [, land, parts] of this.items) {
      for (const list of of === "city" ? [land, parts] : [land]) for (let i = 0; i < list.length; i += 3) this.put(context, list, i, 0);
    }
    const printed = grey.getContext("2d");
    printed.filter = "grayscale(0.9) brightness(1.2)";
    printed.drawImage(colour, 0, 0);
    grey.className = `plan ${of}`;
    return grey;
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

  frame(now) {
    if (this.stopped) return;
    const dt = Math.min(100, now - (this.last ?? now));   // a hidden window's long gap isn't one big step
    this.last = now;
    if (this.done) this.shown = Math.min(1, this.shown + Math.max(dt / SCENE.finish, (1 - this.shown) * dt / 400));
    else {
      const target = Math.min(1, Math.max(0, (this.progress() - this.from) / Math.max(0.01, 1 - SCENE.early - this.from)));
      this.shown += Math.max(0, target - this.shown) * Math.min(1, dt / SCENE.follow);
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
    return this.still ? 0 : Math.max(SCENE.rise, parts.length ? SCENE.late + SCENE.fall + parts.length / 3 * SCENE.storey : 0);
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
    for (let index = this.settled, left = this.turn - this.settled; index < items.length && left > 0; index++) {
      if (begun[index] === null) continue;
      left--;
      const [, land, parts] = items[index];
      const t = now - begun[index];
      const up = this.still ? 1 : Math.min(1, t / SCENE.rise);
      this.moving.globalAlpha = Math.min(1, up * 2.5);
      for (let i = 0; i < land.length; i += 3) this.put(this.moving, land, i, SCENE.deep * (1 - up) ** 2.4);
      for (let i = 0; i < parts.length; i += 3) {
        const down = (t - SCENE.late - i / 3 * SCENE.storey) / SCENE.fall;
        if (down <= 0) break;
        this.moving.globalAlpha = Math.min(1, down * 4);
        this.put(this.moving, parts, i, down < 1 ? -SCENE.high * (1 - down) ** 2.4 : 0);
      }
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
