// The image viewer: wheel to zoom about the cursor, drag to pan, double-click to fit. The image and the boxes over it
// share one transformed layer, so a box is placed in image pixels and follows every zoom and pan.

"use strict";

const ZOOM_STEP = 1.12;   // each notch of the wheel
// A city is fitted by its land, so one size of city is always as big, however tall it is: this share of the viewer is
// left above it for what stands on it, and this many pixels around the rest.
const CITY_SKY = 0.17;
const CITY_EDGE = 12;
const SHEET_CELL = 200;   // a piece's place on a contact sheet, as in tools/contact_sheet.py
const SHEET_FOOT = 8;     // what's left under a sheet that shows whole

class ImageViewer {
  constructor(root) {
    this.root = root;
    root.innerHTML = `
      <div class="viewer-canvas"><div class="viewer-layer" hidden><img alt="" draggable="false"><div class="viewer-boxes"></div></div></div>
      <div class="viewer-placeholder"><i class="icon icon-${root.dataset.icon}"></i><p></p></div>
      <div class="viewer-tools"><button type="button" data-zoom="-1" data-text-title="zoomOut">\u2212</button><output></output><button type="button" data-zoom="1" data-text-title="zoomIn">+</button></div>`;
    this.layer = $(".viewer-layer", root);
    this.img = $("img", root);
    this.boxes = $(".viewer-boxes", root);
    this.placeholder = $(".viewer-placeholder", root);
    this.zoomReadout = $("output", root);
    for (const button of $$("button", root)) {
      for (const press of ["pointerdown", "dblclick"]) button.addEventListener(press, (event) => event.stopPropagation());   // not a pan
      button.addEventListener("click", () => this.zoomBy(button.dataset.zoom * 2));
    }
    this.onDraw = null;   // (event): a viewer to draw on has the plain drag call this, and pans with the middle button or Shift
    root.addEventListener("mousedown", (event) => { if (event.button === 1) event.preventDefault(); });   // no autoscroll
    // data-bounded="width" or "height": the picture fills the viewer that way at the least (a contact sheet less, to show
    // whole), and can't be dragged off into empty space. Unbounded, it fits whole, and can be zoomed out past that and dragged anywhere. See limits().
    this.bounded = root.dataset.bounded;
    this.top = Number(root.dataset.top ?? 0);   // room for what's over the viewer's top: a bounded picture starts below it
    this.fitted = true;   // at the base view, so a resize fits it again
    this.scale = 1;
    this.x = 0;
    this.y = 0;
    this.reset();
    translate(root);

    root.addEventListener("wheel", (event) => this.onWheel(event), { passive: false });
    root.addEventListener("pointerdown", (event) => this.onPointerDown(event));
    root.addEventListener("dblclick", () => this.fit());
    new ResizeObserver(() => {
      if (!root.clientWidth) return;   // its tab is hidden: it has no size to fit to until it's back
      if (this.gallery?.isConnected) this.fitGallery();
      if (this.fitted) this.fit();
      else if (this.hasImage()) this.apply();   // bounded, it's held inside the new size
    }).observe(root);
  }

  /** Put the ``placeholder``, the ``gallery`` or a ``picture`` on show, in place of the others. */
  show(what) {
    this.placeholder.hidden = what !== "placeholder";
    this.layer.hidden = what !== "picture";
    this.root.classList.toggle("has-image", what === "picture");
  }

  /** Say ``message``, or the words at ``key``, in place of a picture. */
  setMessage(message, key) {
    this.clear();
    this.size = null;
    this.img.removeAttribute("src");
    this.show("placeholder");
    const text = $("p", this.placeholder);
    text.textContent = message;
    delete text.dataset.text;
    if (key) text.dataset.text = key;
    translate(this.placeholder);
  }

  /** Back to what it says before it has anything to show, in whichever language is current. */
  reset() {
    this.setMessage("", this.root.dataset.message);
  }

  /** Show ``{src}``, or say it's ``{missing}``; resolves once it's on screen.
   *
   *  A picture the size of the one showing (the next preview, the same layout drawn again) swaps in where it is,
   *  keeping the zoom and the pan; another size is fitted to the viewer and fades in. */
  async load(payload) {
    if (!payload.src) {
      this.setMessage(fill(TEXT.imageMissing, { path: payload.missing }));
      return false;
    }
    const next = new Image();
    next.src = payload.src;
    try {
      await next.decode();
    } catch {
      this.setMessage(fill(TEXT.imageFailed, { src: payload.src }));
      return false;
    }
    const size = { width: next.naturalWidth, height: next.naturalHeight };
    await this.scene?.finish();   // a city going up is let land first; its render then takes its place
    const keepView = this.hasImage() && size.width === this.size.width && size.height === this.size.height;
    this.gallery?.remove();
    if (!keepView) this.layer.classList.add("loading");
    this.img.src = payload.src;
    await this.img.decode().catch(() => {});   // decoded already: ready to paint at once
    this.clearScene();
    this.size = { ...size, land: keepView ? this.size.land : undefined };
    if (keepView) return true;
    this.show("picture");
    this.fit();
    requestAnimationFrame(() => this.layer.classList.remove("loading"));   // fade the new image in
    return true;
  }

  /** Put a city up: ``{plan, sheet}`` are its files' addresses, and ``progress()`` how far its build is, 0 to 1, if
   *  it's being built. If it can't, what's on show stays. */
  async startScene({ plan, sheet }, progress) {
    const asked = this.asked = {};
    let scene;
    if (progress) {
      const [answer, pictures] = await Promise.all([fetch(plan), loadSheet(sheet)]);
      if (!answer.ok) throw new Error(`${plan}: ${answer.status}`);
      scene = new CityScene(await answer.json(), pictures, progress);
    } else {
      scene = await CityPlan.load(plan, sheet, this.root.classList.contains("show-streets") ? "streets" : "city");
    }
    if (asked !== this.asked) {   // another was asked for since
      scene.dispose();
      return;
    }
    // A city as big as the one on show keeps the zoom and the pan, over the same part of its land.
    const before = this.hasImage() && !this.fitted && this.size.land;
    const [landX, landY, landWidth] = scene.land;
    this.clear();
    this.scene = scene;
    this.root.classList.toggle("planned", !progress);
    this.img.hidden = true;
    this.layer.prepend(scene.element);
    this.size = { width: scene.width, height: scene.height, land: scene.land };
    this.show("picture");
    if (before && before[2] === landWidth) {
      this.x += (before[0] - landX) * this.scale;
      this.y += (before[1] - landY) * this.scale;
      this.apply();
    } else this.fit();
  }

  /** While another city is on its way, the one on show fades and stays put: it can't be zoomed or dragged. */
  setBusy(busy) {
    this.busy = busy;
    this.root.classList.toggle("busy", busy);
  }

  clearScene() {
    this.scene?.dispose();
    this.scene = null;
    this.root.classList.remove("planned");
    this.img.hidden = false;
  }

  clear() {
    this.gallery?.remove();
    this.clearScene();
  }

  /** The ``index``-th (from 1) piece a run has rendered, added to a gallery that grows while it renders the rest.
   *  The first piece starts the gallery afresh, laid out as the finished image that replaces it: a sheet of
   *  ``columns`` by ``rows``. */
  addPiece(index, [columns, rows], src) {
    if (index === 1 || !this.gallery?.isConnected) {
      this.gallery?.remove();
      this.gallery = make("div", { className: "viewer-gallery" });
      this.sheet = [columns * SHEET_CELL, rows * SHEET_CELL];
      this.gallery.style.setProperty("--columns", columns);
      $(".viewer-tools", this.root).before(this.gallery);
      this.show("gallery");
      this.fitGallery();
    }
    this.gallery.append(make("img", { alt: "", draggable: false, src }));
    this.gallery.scrollTo({ top: this.gallery.scrollHeight, behavior: "smooth" });   // keep the newest in view
  }

  fitGallery() {
    if (this.root.clientWidth) this.gallery.style.setProperty("--cell", `${SHEET_CELL * this.sheetScale(...this.sheet)}px`);
  }

  /** The scale a contact sheet is shown at: whole, if its pieces aren't smaller than ten across the viewer, and never
   *  wider than it. */
  sheetScale(width, height) {
    const { clientWidth: w, clientHeight: h } = this.root;
    return Math.min(w / width, Math.max((h - this.top - SHEET_FOOT) / height, w / (10 * SHEET_CELL)));
  }

  hasImage() {
    return !this.layer.hidden && Boolean(this.size);
  }

  /** What the view may be, in scale: ``base``, that of the base view, where the picture goes across the viewer's width
   *  (see sheetScale()) or down its height (bounded), is whole in it (unbounded), or fits by its land (a city); and ``min`` and ``max``, how
   *  far it zooms: bounded, never smaller; unbounded, 12 notches smaller; and 40 notches bigger (1.12x a notch). */
  limits() {
    const { clientWidth: w, clientHeight: h } = this.root;
    const { width, height, land } = this.size;
    const across = w / width;
    const down = h / height;
    let base = { width: this.sheetScale(width, height), height: down }[this.bounded] ?? Math.min(across, down);
    let min = this.bounded ? base : base * ZOOM_STEP ** -12;
    if (land) {
      base = Math.min((w - 2 * CITY_EDGE) / land[2], (h * (1 - CITY_SKY) - CITY_EDGE) / land[3]);
      min = Math.min(base, 0.9 * across, 0.9 * down);
    }
    return { base, min, max: base * ZOOM_STEP ** 40 };
  }

  /** The view brought within its limits: the middle of a city's land stays in view; another picture, bounded, stays
   *  inside, centred where it's smaller than the viewer, its edges no further in than the viewer's where it's bigger. */
  constrain() {
    const { clientWidth: w, clientHeight: h } = this.root;
    if (!w) return;   // hidden: held to nothing, it would lose its place
    const { min, max } = this.limits();
    this.scale = clamp(this.scale, min, max);
    if (this.size.land) {
      const [x, y, width, height] = this.size.land.map((value) => value * this.scale);
      this.x = clamp(this.x, -x - width / 2, w - x - width / 2);
      this.y = clamp(this.y, -y - height / 2, h - y - height / 2);
    } else if (this.bounded) {
      const hold = (at, start, room, size) => (size <= room ? start + (room - size) / 2 : clamp(at, start + room - size, start));
      this.x = hold(this.x, 0, w, this.size.width * this.scale);
      this.y = hold(this.y, this.top, h - this.top, this.size.height * this.scale);
    }
  }

  /** The base view: at the base scale, centred, and from the top when it fills the width (a tall contact sheet is
   *  read by dragging down it); a city's land with its foot near the viewer's. */
  fit() {
    if (!this.hasImage()) return;
    const { clientWidth: w, clientHeight: h } = this.root;
    const [x, y, width, height] = this.size.land ?? [0, 0, this.size.width, this.size.height];
    this.fitted = true;
    this.scale = this.limits().base;
    this.x = w / 2 - (x + width / 2) * this.scale;
    if (this.size.land) this.y = h - CITY_EDGE - (y + height) * this.scale;
    else this.y = this.bounded === "width" ? this.top : (h - height * this.scale) / 2;
    this.apply();
  }

  apply() {
    if (this.hasImage()) this.constrain();
    this.layer.style.transform = `translate(${this.x}px, ${this.y}px) scale(${this.scale})`;
    this.boxes.style.setProperty("--pixel", `${1 / this.scale}px`);   // their outlines and buttons are as big at any zoom
    this.boxes.style.setProperty("--unzoom", 1 / this.scale);
    this.zoomReadout.value = `${Math.round(this.scale * 100)}%`;
  }

  /** The image pixel under a pointer, clamped to the image. */
  toImage(event) {
    const rect = this.root.getBoundingClientRect();
    const { width, height } = this.size;
    return {
      x: clamp((event.clientX - rect.left - this.x) / this.scale, 0, width - 1),
      y: clamp((event.clientY - rect.top - this.y) / this.scale, 0, height - 1),
    };
  }

  /** Draw boxes over the image, each ``{x, y, width, height}`` in its pixels, and a button on it if it has ``remove()``. */
  setBoxes(boxes) {
    this.boxes.replaceChildren(...boxes.map(({ x: left, y: top, width, height, remove }) => {
      const box = make("div", { className: "viewer-box" });
      for (const [side, pixels] of Object.entries({ left, top, width, height })) box.style[side] = `${pixels}px`;
      if (remove) {
        const button = make("button", { type: "button", textContent: "\u00d7", title: TEXT.page.map.remove, ariaLabel: TEXT.page.map.remove });
        for (const press of ["pointerdown", "dblclick"]) button.addEventListener(press, (event) => event.stopPropagation());   // not a pan
        button.addEventListener("click", remove);
        box.append(button);
      }
      return box;
    }));
  }

  // A notch of the wheel at a time, about the cursor.
  onWheel(event) {
    event.preventDefault();
    const rect = this.root.getBoundingClientRect();
    this.zoomBy(-event.deltaY / 100, event.clientX - rect.left, event.clientY - rect.top);
  }

  /** Zoom by ``notches`` about a point of the viewer (its centre by default), within limits(). */
  zoomBy(notches, mx = this.root.clientWidth / 2, my = this.root.clientHeight / 2) {
    if (this.busy || !this.hasImage()) return;
    const { min, max } = this.limits();
    const scale = clamp(this.scale * ZOOM_STEP ** notches, min, max);
    if (scale === this.scale) return;
    const factor = scale / this.scale;
    this.fitted = false;
    this.scale = scale;
    this.x = mx - (mx - this.x) * factor;
    this.y = my - (my - this.y) * factor;
    this.apply();
  }

  onPointerDown(event) {
    const middle = this.onDraw && event.button === 1;
    if (this.busy || (event.button !== 0 && !middle) || !this.hasImage()) return;
    if (this.onDraw && !middle && !event.shiftKey) {
      this.onDraw(event);
      return;
    }
    const startX = event.clientX - this.x;
    const startY = event.clientY - this.y;
    this.root.classList.add("dragging");
    drag(this.root, event, (at) => {
      this.x = at.clientX - startX;
      this.y = at.clientY - startY;
      this.apply();
    }, () => this.root.classList.remove("dragging"));
  }
}
