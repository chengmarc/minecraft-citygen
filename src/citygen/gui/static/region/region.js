// The region map: the world from above, where Shift+drag selects an area snapped to whole chunks.
// The preview's ``meta`` maps its pixels to blocks: block x0..x1 and z0..z1, ``step`` blocks per pixel.

"use strict";

const CHUNK_SIZE = 16;

class RegionMap {
  constructor(dialog, api) {
    this.dialog = dialog;
    this.api = api;
    this.viewer = new ImageViewer($(".viewer", dialog));
    this.viewer.interceptPointer = (event) => this.onPointerDown(event);
    this.status = $(".foot-info > .status", dialog);
    // The same run bar as the tabs', in the footer in the selection's place while the map is being drawn (a cached
    // one opens at once): the footer is the buttons' height either way, so the map never changes size under it.
    this.runbar = $(".runbar", dialog);
    this.progress = $(".progress", this.runbar);
    this.applyButton = $('[data-action="apply"]', dialog);
    this.meta = null;
    this.selection = null;   // [[x, y, z], [x, y, z]] in blocks
    this.reveal = new ChunkReveal(this.viewer);
    this.frames = Promise.resolve();   // the map's pictures, shown one after another
    this.drawn = 0;                    // how far down it's drawn, from 0 to 1
    this.opening = 0;                  // which opening of the dialog the pictures belong to
    this.waiting = 0;                  // pictures queued behind the one popping in
    this.lastPicture = null;           // when the last picture arrived, or the drawing started: what each strip took

    this.applyButton.addEventListener("click", () => {
      this.onApply(...this.selection);
      dialog.close();
    });
  }

  setProgress(percent) {
    this.progress.classList.toggle("running", percent < 100);
    this.progress.ariaValueNow = Math.round(percent);
    $(".progress-chunk", this.progress).style.width = `${percent}%`;
  }

  /** Open on ``bounds`` ({start, end} in blocks); ``onApply(start, end)`` gets the chosen area. */
  async open(title, bounds, onApply) {
    $("h2", this.dialog).textContent = title;
    this.bounds = bounds;
    this.onApply = onApply;
    this.meta = null;
    this.selection = null;
    this.opening += 1;
    this.lastPicture = null;
    this.reveal.finish();
    this.drawn = 0;
    this.applyButton.disabled = true;
    this.viewer.reset();
    this.viewer.setOverlay(null);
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
   *  there isn't one. The area can be chosen from the first picture on: later ones keep the view and the choice. */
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
          if (shown) this.selectWorld(this.bounds.start, this.bounds.end);   // the status reads it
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
   *  they're all in. The view and the selection stay. */
  async showFrame(payload, ready, first, opening, drawTime) {
    const next = await ready;
    if (!next || !this.dialog.open || opening !== this.opening) return;
    const drawn = payload.partial ? payload.drawn : 1;
    const tile = Math.max(8, Math.round(CHUNK_SIZE / this.meta.step));
    const height = next.naturalHeight;
    const row = (fraction) => (fraction >= 1 ? height : Math.min(height, Math.round((fraction * height) / tile) * tile));
    if (first) {   // the map's size, nothing in it yet: fitted, with the area's box on it, before the first chunks pop in
      await this.viewer.load({ src: make("canvas", { width: next.naturalWidth, height }).toDataURL() });
      if (!this.selection) this.selectWorld(this.bounds.start, this.bounds.end);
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

  /** Shift+drag selects; a plain drag is left to the viewer, to pan. */
  onPointerDown(event) {
    if (!event.shiftKey || !this.meta) return false;
    const first = this.chunkAt(event);
    const select = (at) => this.selectChunks(first, this.chunkAt(at));
    select(event);
    drag(this.viewer.root, event, select, select);
    return true;
  }

  /** Select whole chunks from ``first`` to ``second`` (corners, either order), clipped to the map. */
  selectChunks(first, second) {
    const { step, ...map } = this.meta;
    const span = (a, b, start, end) => (
      [Math.max(start, Math.min(a, b) * CHUNK_SIZE), Math.min(end, (Math.max(a, b) + 1) * CHUNK_SIZE - 1)]
    );
    const [x0, x1] = span(first[0], second[0], map.x0, map.x1);
    const [z0, z1] = span(first[1], second[1], map.z0, map.z1);
    // The height range isn't chosen on the map: it stays the area's own.
    this.selection = [[x0, this.bounds.start[1], z0], [x1, this.bounds.end[1], z1]];
    this.viewer.setOverlay({
      x: (x0 - map.x0) / step, y: (z0 - map.z0) / step, width: (x1 + 1 - x0) / step, height: (z1 + 1 - z0) / step,
    });
    this.applyButton.disabled = false;
    this.status.textContent = fill(TEXT.selection, {
      x0, x1, z0, z1, chunksX: Math.abs(first[0] - second[0]) + 1, chunksZ: Math.abs(first[1] - second[1]) + 1,
    });
  }

  /** Select the chunks a block area covers. */
  selectWorld(start, end) {
    this.selectChunks(...[start, end].map(([x, , z]) => [Math.floor(x / CHUNK_SIZE), Math.floor(z / CHUNK_SIZE)]));
  }
}
