// A city before it's built, as a plan: in black and white, and nothing in it moves.

"use strict";

/** The pieces' sheet at ``url``, nearly grey and a little brighter. The last one asked for is kept, for the next city. */
let printed = {};
async function printedSheet(url) {
  if (printed.url === url) return printed.canvas;
  const sheet = await loadSheet(url);
  const canvas = new OffscreenCanvas(sheet.width, sheet.height);
  const context = canvas.getContext("2d");
  context.filter = "grayscale(0.9) brightness(1.2)";
  context.drawImage(sheet, 0, 0);
  printed = { url, canvas };
  return canvas;
}

/** ``city``, as CityScene takes it, drawn whole from its ``sheet``: ``{element, width, height, land}``. It's two pictures,
 *  its streets and the whole city, and the one the user is looking at shows (viewer.css), so switching is instant. */
function cityPlan({ width, height, land, pictures, items }, sheet) {
  const element = make("div", { className: "city-scene" });
  for (const view of ["streets", "city"]) {
    const canvas = make("canvas", { width, height, className: `plan ${view}` });
    const context = canvas.getContext("2d");
    for (const [, ground, parts] of items) {
      for (const list of view === "city" ? [ground, parts] : [ground]) {
        for (let i = 0; i < list.length; i += 3) {
          const [x, y, w, h] = pictures[list[i]];
          context.drawImage(sheet, x, y, w, h, list[i + 1], list[i + 2], w, h);
        }
      }
    }
    element.append(canvas);
  }
  return { element, width, height, land };
}
