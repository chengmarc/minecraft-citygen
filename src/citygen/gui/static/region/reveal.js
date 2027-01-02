// The region map's chunks popping in, once it's drawn (region.js).

"use strict";

const POP_IN_MS = 900;
// Its shape, as shares of that time: each chunk's pop, and the spread of their starts across the map, down it, and at
// random. They add up to the whole.
const POP = 0.4;
const ACROSS = 0.25;
const DOWN = 0.25;
const JITTER = 0.1;
const MOST_ACROSS = 96;   // on a bigger map several chunks pop in as one, so it stays smooth

/** Pop the picture ``viewer`` shows in, ``chunk`` pixels square at a time, in a wave from its top left: on a canvas in
 *  its place, until it's all there or another picture is on show. */
async function popIn(viewer, chunk) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const { img, size: { width, height } } = viewer;
  const { src } = img;
  const canvas = make("canvas", { className: "viewer-reveal", width, height });
  const context = canvas.getContext("2d");
  const side = Math.max(Math.round(chunk), Math.ceil(Math.max(width, height) / MOST_ACROSS));
  const tiles = [];
  for (let y = 0; y < height; y += side) {
    for (let x = 0; x < width; x += side) {
      tiles.push({ x, y, start: (x / width) * ACROSS + (y / height) * DOWN + Math.random() * JITTER });
    }
  }
  img.style.visibility = "hidden";
  img.after(canvas);
  const picture = await createImageBitmap(img);   // kept by the graphics card: drawn from the image itself, it stutters
  let at = 0;   // how far along it is, from 0 to 1
  let last = null;
  requestAnimationFrame(function frame(now) {
    at += Math.min(50, now - (last ?? now)) / POP_IN_MS;   // a long gap, as the dialog opens, isn't one big step
    last = now;
    if (at >= 1 || img.src !== src) {
      canvas.remove();
      picture.close();
      img.style.visibility = "";
      return;
    }
    context.clearRect(0, 0, width, height);
    for (const { x, y, start } of tiles) {
      const shown = 1 - (1 - clamp((at - start) / POP, 0, 1)) ** 3;   // ease out
      if (!shown) continue;
      const scale = 0.6 + 0.4 * shown;
      const inset = (side * (1 - scale)) / 2;
      context.globalAlpha = shown;
      context.drawImage(picture, x, y, side, side, x + inset, y + inset, side * scale, side * scale);
    }
    requestAnimationFrame(frame);
  });
}
