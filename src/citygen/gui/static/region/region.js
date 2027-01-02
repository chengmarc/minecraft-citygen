// The region map: the world from above, where each drag adds an area, snapped to whole chunks.
// The preview's ``meta`` maps its pixels to blocks: block x0..x1 and z0..z1, ``step`` blocks per pixel.

"use strict";

const CHUNK_SIZE = 16;
const CLICK_PIXELS = 4;   // a press that moves less is a click, and adds nothing

class RegionMap {
  constructor(dialog, api) {
    this.dialog = dialog;
    this.api = api;
    this.viewer = new ImageViewer($(".viewer", dialog));
    this.viewer.onDraw = (event) => this.onDraw(event);
    this.viewer.root.classList.add("draws");
    this.hint = $(".map-hint", dialog);   // what to do, over the map while nothing's chosen
    this.status = $(".foot-info > .status", dialog);
    // The same run bar as the tabs', in the footer in the selection's place while the map is being drawn (a cached
    // one opens at once): the footer is the buttons' height either way, so the map never changes size under it.
    this.runbar = $(".runbar", dialog);
    this.progress = $(".progress", this.runbar);
    this.applyButton = $('[data-action="apply"]', dialog);
    this.meta = null;
    this.areas = [];      // {start, end}, each [x, y, z] in blocks
    this.reveal = new ChunkReveal(this.viewer);
    this.frames = Promise.resolve();   // the map's pictures, shown one after another
    this.drawn = 0;                    // how far down it's drawn, from 0 to 1
    this.opening = 0;                  // which opening of the dialog the pictures belong to
    this.waiting = 0;                  // pictures queued behind the one popping in
    this.lastPicture = null;           // when the last picture arrived, or the drawing started: what each strip took

    this.applyButton.addEventListener("click", () => {
      this.onApply(this.areas);
      dialog.close();
    });
  }

  setProgress(percent) {
    this.progress.classList.toggle("running", percent < 100);
    this.progress.ariaValueNow = Math.round(percent);
    $(".progress-chunk", this.progress).style.width = `${percent}%`;
  }

  /** Open with ``areas`` of ``kind`` chosen; ``onApply(areas)`` gets those chosen in the end, which can be none if there
   *  are some to begin with, but for the roads'. */
  async open(kind, areas, onApply) {
    $("h2", this.dialog).textContent = TEXT.areaTitles[kind];
    this.hint.textContent = TEXT.areaHints[kind];
    this.hint.hidden = true;
    this.areas = areas;
    this.canClear = kind !== "road" && areas.length > 0;
    this.onApply = onApply;
    this.meta = null;
    this.opening += 1;
    this.lastPicture = null;
    this.reveal.finish();
    this.drawn = 0;
    this.applyButton.disabled = true;
    this.viewer.reset();
    this.viewer.setBoxes([]);
    this.status.textContent = TEXT.mapLoading;
    this.runbar.classList.remove("active");
    this.setProgress(0);
    this.dialog.showModal();   // before asking: a cached map can answer at once
    const answer = await this.api.load_world_map();
    if (answer.error) {
      this.dialog.close();
      showError(describeError(answer.error, "extract"));
    }
  }

  /** A ``worldMap`` event: drawing progress, the map so far (``partial``) while it's drawn, then the map; or why
   *  there isn't one. Areas can be chosen from the first picture on: later ones keep the view and the choice. */
  receive(payload) {
    if (!this.dialog.open) return;
    if ("error" in payload || "missing" in payload) {
      const message = "missing" in payload ? fill(TEXT.mapMissing, { path: payload.missing }) : payload.error || TEXT.mapFailed;
      this.reveal.finish();
      this.runbar.classList.remove("active");
      this.viewer.setMessage(message);
      this.status.textContent = message;
    } else if (payload.src) {
      const first = !this.meta;
      this.meta = payload.meta;
      if (!payload.partial) {
        this.setProgress(100);
        this.runbar.classList.remove("active");
      }
      if (first && !payload.partial) {   // a cached map: all of it, at once
        this.viewer.load(payload).then((shown) => {
          if (shown) this.showAreas();
        });
      } else {
        // Fetched now, as it's announced; shown in its turn, after the band before it has popped in.
        const picture = new Image();
        picture.src = payload.src;
        const ready = picture.decode().then(() => picture, () => null);
        const now = performance.now();
        const drawTime = now - (this.lastPicture ?? now);   // how long the engine took to draw this strip
        this.lastPicture = now;
        const opening = this.opening;
        this.waiting += 1;
        this.frames = this.frames.then(() => {
          this.waiting -= 1;
          return this.showFrame(payload, ready, first, opening, drawTime);
        });
      }
    } else {
      this.lastPicture ??= performance.now();   // the drawing's started: the first strip is timed from here
      this.runbar.classList.add("active");
      this.setProgress((payload.completed / payload.total) * 100);
    }
  }

  /** One more picture of the map being drawn: the newly drawn rows' chunks pop in, the next picture waiting until
   *  they're all in. The view and the areas stay. */
  async showFrame(payload, ready, first, opening, drawTime) {
    const next = await ready;
    if (!next || !this.dialog.open || opening !== this.opening) return;
    const drawn = payload.partial ? payload.drawn : 1;
    const tile = Math.max(8, Math.round(CHUNK_SIZE / this.meta.step));
    const height = next.naturalHeight;
    const row = (fraction) => (fraction >= 1 ? height : Math.min(height, Math.round((fraction * height) / tile) * tile));
    if (first) {   // the map's size, nothing in it yet: fitted, with the areas' boxes on it, before the first chunks pop in
      await this.viewer.load({ src: make("canvas", { width: next.naturalWidth, height }).toDataURL() });
      this.showAreas();
    }
    // As long as the strip took to draw; faster by as many pictures as are waiting, so it never falls behind.
    const duration = Math.min(Math.max(drawTime, STRIP_MIN_MS), STRIP_MAX_MS) / (1 + this.waiting);
    await this.reveal.play(next, row(this.drawn), row(drawn), tile, duration);
    if (opening !== this.opening) return;
    this.viewer.img.src = payload.src;              // the whole new picture, the same as the canvas over it shows
    await this.viewer.img.decode().catch(() => {});
    this.reveal.finish();
    this.drawn = drawn;
  }

  chunkAt(event) {
    const { x0, z0, x1, z1, step } = this.meta;
    const point = this.viewer.toImage(event);
    const worldX = x0 + Math.min(Math.floor(point.x * step), x1 - x0);
    const worldZ = z0 + Math.min(Math.floor(point.y * step), z1 - z0);
    return [Math.floor(worldX / CHUNK_SIZE), Math.floor(worldZ / CHUNK_SIZE)];
  }

  /** A drag adds an area. */
  onDraw(event) {
    if (!this.meta) return;
    const first = this.chunkAt(event);
    let area = null;   // until it has moved enough to be a drag
    const draw = (at) => {
      if (!area && Math.hypot(at.clientX - event.clientX, at.clientY - event.clientY) < CLICK_PIXELS) return;
      area = this.areaBetween(first, this.chunkAt(at));
      this.showAreas(area);
    };
    drag(this.viewer.root, event, draw, (at) => {
      draw(at);
      if (!area) return;
      const inside = (other) => [0, 2].every((axis) => other.start[axis] >= area.start[axis] && other.end[axis] <= area.end[axis]);
      this.areas = [...this.areas.filter((other) => !inside(other)), area];   // it takes the place of those it covers
      this.showAreas();
    });
  }

  /** The whole chunks from ``first`` to ``second`` (corners, either order), clipped to the map. */
  areaBetween(first, second) {
    const { meta } = this;
    const from = (axis, edge) => Math.max(edge, Math.min(first[axis], second[axis]) * CHUNK_SIZE);
    const to = (axis, edge) => Math.min(edge, (Math.max(first[axis], second[axis]) + 1) * CHUNK_SIZE - 1);
    return { start: [from(0, meta.x0), 0, from(1, meta.z0)], end: [to(0, meta.x1), 0, to(1, meta.z1)] };   // any height
  }

  /** Draw the areas, and the one being dragged, if there is one; the status says which, or how many. */
  showAreas(dragged) {
    const { x0: left, z0: top, step } = this.meta;
    const box = ({ start, end }) => {
      const [x0, x1] = [start[0], end[0]].sort((a, b) => a - b);
      const [z0, z1] = [start[2], end[2]].sort((a, b) => a - b);
      return { x0, x1, z0, z1, x: (x0 - left) / step, y: (z0 - top) / step, width: (x1 + 1 - x0) / step, height: (z1 + 1 - z0) / step };
    };
    const remove = (area) => () => {
      this.areas = this.areas.filter((other) => other !== area);
      this.showAreas();
    };
    this.viewer.setBoxes([...this.areas.map((area) => ({ ...box(area), remove: remove(area) })), ...(dragged ? [box(dragged)] : [])]);
    this.hint.hidden = Boolean(dragged) || this.areas.length > 0;
    this.applyButton.disabled = Boolean(dragged) || !(this.areas.length || this.canClear);
    const one = dragged ?? (this.areas.length === 1 ? this.areas[0] : null);
    if (one) {
      const { x0, x1, z0, z1 } = box(one);
      const chunks = (a, b) => Math.floor(b / CHUNK_SIZE) - Math.floor(a / CHUNK_SIZE) + 1;
      this.status.textContent = fill(TEXT.selection, { x0, x1, z0, z1, chunksX: chunks(x0, x1), chunksZ: chunks(z0, z1) });
    } else this.status.textContent = this.areas.length ? fill(TEXT.selections, { count: this.areas.length }) : TEXT.areaNotSelected;
  }
}
