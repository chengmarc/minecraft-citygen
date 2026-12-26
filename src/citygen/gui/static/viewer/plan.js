// A city before it's built, as a plan: in black and white, and nothing in it moves. It's two pictures, its streets and
// the whole city, and the one the user is looking at shows (viewer.css), so switching is instant.
//
// They're drawn on a thread of their own. A big city is thousands of pieces, which would hold the page up for a moment
// each time, and Preview is pressed over and over.

"use strict";

/** What the thread runs; nothing outside it is there. For ``{id, plan, sheet, first}``, it answers ``{id, view, width,
 *  height, land, picture}`` for each view, the ``first`` one asked for first, or ``{id, error}``.
 *
 *  It puts the pieces together pixel by pixel, in one stretch of memory it keeps. Every pixel of them is there or it
 *  isn't, so that's a copy; and a canvas here would go through the graphics card and back, which is slower by far. */
function drawPlans() {
  let kept = {};              // the pieces' pixels, already in black and white, for the next city too
  let page = new Uint32Array();

  async function read(url) {
    const answer = await fetch(url);
    if (!answer.ok) throw new Error(`${url}: ${answer.status}`);
    return answer;
  }

  /** The sheet's pixels, nearly grey and a little brighter. */
  async function printed(url) {
    if (kept.url === url) return kept;
    const colour = await createImageBitmap(await (await read(url)).blob());
    const { width, height } = colour;
    const context = new OffscreenCanvas(width, height).getContext("2d", { willReadFrequently: true });
    context.drawImage(colour, 0, 0);
    colour.close();
    const { data } = context.getImageData(0, 0, width, height);
    for (let i = 0; i < data.length; i += 4) {
      const grey = 0.9 * (0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2]);
      for (let c = i; c < i + 3; c++) data[c] = 1.2 * (grey + 0.1 * data[c]);   // held to 255 by the array
    }
    kept = { url, width, pixels: new Uint32Array(data.buffer) };
    return kept;
  }

  let latest = 0;
  onmessage = async ({ data: { id, plan, sheet, first } }) => {
    latest = id;
    try {
      const [{ width, height, land: ground, pictures, items }, pieces] = await Promise.all([read(plan).then((answer) => answer.json()), printed(sheet)]);
      for (const view of first === "streets" ? ["streets", "city"] : ["city", "streets"]) {
        if (id !== latest) return;   // another city was asked for
        if (page.length < width * height) page = new Uint32Array(width * height);
        const picture = page.subarray(0, width * height).fill(0);
        for (const [, land, parts] of items) {
          for (const list of view === "city" ? [land, parts] : [land]) {
            for (let i = 0; i < list.length; i += 3) {
              const [sx, sy, w, h] = pictures[list[i]];
              for (let y = 0; y < h; y++) {
                let from = (sy + y) * pieces.width + sx;
                let to = (list[i + 2] + y) * width + list[i + 1];
                for (const end = from + w; from < end; from++, to++) if (pieces.pixels[from]) picture[to] = pieces.pixels[from];
              }
            }
          }
        }
        const bitmap = await createImageBitmap(new ImageData(new Uint8ClampedArray(picture.buffer, 0, width * height * 4), width, height));
        postMessage({ id, view, width, height, land: ground, picture: bitmap }, [bitmap]);
        await new Promise((resolve) => setTimeout(resolve));   // hear of another city before the second picture
      }
    } catch (error) {
      postMessage({ id, error: String(error) });
    }
  };
}

const planner = new Worker(URL.createObjectURL(new Blob([`"use strict"; (${drawPlans})()`], { type: "text/javascript" })));
let plansAsked = 0;

class CityPlan {
  /** The plan whose files are at ``plan`` and ``sheet``, once its ``first`` view is drawn; the other joins it. */
  static load(plan, sheet, first) {
    const id = ++plansAsked;
    const absolute = (url) => new URL(url, location.href).href;   // the thread has no address of its own
    return new Promise((resolve, reject) => {
      const city = new CityPlan();
      const hear = ({ data }) => {
        if (data.id > id) planner.removeEventListener("message", hear);
        if (data.id !== id) return;
        if (data.error) reject(new Error(data.error));
        else {
          city.add(data);
          resolve(city);
        }
      };
      planner.addEventListener("message", hear);
      planner.postMessage({ id, plan: absolute(plan), sheet: absolute(sheet), first });
    });
  }

  constructor() {
    this.element = document.createElement("div");
    this.element.className = "city-scene";
  }

  add({ view, width, height, land, picture }) {
    if (this.disposed) {
      picture.close();
      return;
    }
    Object.assign(this, { width, height, land });
    const canvas = Object.assign(document.createElement("canvas"), { width, height, className: `plan ${view}` });
    canvas.getContext("bitmaprenderer").transferFromImageBitmap(picture);
    this.element.append(canvas);
  }

  // As CityScene's: there's nothing under way to wait for or to stop.
  finish() {}
  stop() {}

  dispose() {
    this.disposed = true;
    for (const canvas of $$("canvas", this.element)) canvas.getContext("bitmaprenderer").transferFromImageBitmap(null);
    discard(this.element);
  }
}
