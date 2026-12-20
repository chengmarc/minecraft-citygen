/* The landing page: the city in the hero, the app's tabs, and the marked building. rendered/ is made by
   promo/generator/landing_page.py. */
import { CELL, planCity } from "./planner.js";

const rendered = name => new URL(`rendered/${name}`, import.meta.url).href;
const $ = id => document.getElementById(id);
const still = matchMedia("(prefers-reduced-motion: reduce)");
const load = src => { const img = new Image(); img.src = src; return img.decode().then(() => img); };

/* ---------- The city ---------- */
/* What has to be drawn before what: an item goes after everything in the cells behind it. */
function backToFront(city) {
  const { n, items, taken } = city, owner = new Array(n * n), out = [];
  for (const it of items) for (let z = it.y; z < it.y + it.h; z++) for (let x = it.x; x < it.x + it.w; x++) owner[z * n + x] = it;
  for (let i = 0; i < n * n; i++) owner[i] ??= { kind: "bare", x: i % n, y: i / n | 0, w: 1, h: 1, parts: [] };
  const visit = it => {
    if (it.done) return;
    it.done = true;
    if (it.x) for (let z = it.y; z < it.y + it.h; z++) visit(owner[z * n + it.x - 1]);
    if (it.y) for (let x = it.x; x < it.x + it.w; x++) visit(owner[(it.y - 1) * n + x]);
    out.push(it);
  };
  for (let sum = 0; sum < 2 * n; sum++) for (let x = Math.max(0, sum - n + 1); x <= Math.min(sum, n - 1); x++) visit(owner[(sum - x) * n + x]);
  return out;
}

const view = $("city"), PAD = 12;
let run = 0;

/* A building set: what the planner needs to know of its pieces, and their sprites. Asked for again if it failed. */
const sets = {};
const loadSet = name => sets[name] ??= Promise.all([
  fetch(rendered(`city-${name}.json`)).then(r => { if (!r.ok) throw new Error(`${r.url}: ${r.status}`); return r.json(); }),
  load(rendered(`sprites-${name}.webp`)),
]).catch(error => { delete sets[name]; throw error; });

async function build(seed, animate = true) {
  const mine = ++run, name = $("set").value, size = +$("size").value, density = +$("density").value;
  const [set, atlas] = await loadSet(name);
  if (mine !== run) return;
  const city = planCity(seed, size, density, set), order = backToFront(city), spr = set.spr;

  // Where each sprite lands: 4 x 2 pixels of ground and 3 of height to a block, as the app renders a city.
  const iso = (bx, bz, y) => [(bx - bz) * 2, bx + bz - y * 3];
  let top = 0;
  for (const it of order) {
    it.draw = [];
    if (it.kind === "building" || it.kind === "bare" || it.kind === "tree")
      for (let z = it.y; z < it.y + it.h; z++) for (let x = it.x; x < it.x + it.w; x++) it.draw.push([spr.g, ...iso(x * CELL, z * CELL, -set.g_off), true]);
    for (const [key, y] of it.parts) {
      const s = spr[key];
      if (!s) continue;
      const at = iso(it.bx, it.bz, y);
      it.draw.push([s, ...at, false]);
      top = Math.max(top, -(at[1] + s[5]));
    }
  }
  const half = size * CELL * 2, w = half * 2 + PAD * 2, h = Math.ceil(top) + half + PAD * 2, ox = half + PAD, oy = Math.ceil(top) + PAD;
  const done = document.createElement("canvas"); done.width = w; done.height = h;   // what has landed
  const ctx = done.getContext("2d");
  const put = (c, [s, x, y], drop = 0) => c.drawImage(atlas, s[0], s[1], s[2], s[3], ox + x + s[4], oy + y + s[5] - drop, s[2], s[3]);

  const count = k => order.filter(it => it.kind === k).length, marks = city.placed.filter(p => p.b.type === 2).length;
  const say = (id, text) => $(id).textContent = text;
  say("f-seed", `Seed ${seed}`); say("f-houses", `${city.placed.length - marks} houses`);
  say("f-marks", `${marks} landmarks`); say("f-trees", `${count("tree").toLocaleString("en")} trees`); say("f-size", `${size * CELL} × ${size * CELL} blocks`);

  const show = () => {
    view.width = w; view.height = h;
    view.parentNode.classList.toggle("low", name === "medieval");
    view.style.width = `calc(var(--city) * ${w / (half * 2)})`;
  };
  const grow = p => $("grass").style.setProperty("--grown", `${p * 100}%`);
  if (!animate || still.matches) {
    for (const it of order) for (const d of it.draw) put(ctx, d);
    show(); view.getContext("2d").drawImage(done, 0, 0); grow(1);
    return;
  }

  // The ground and the roads first, then the rest lands piece by piece from the far corner to the near one.
  for (const it of order) for (const d of it.draw) if (d[3] || it.kind === "road") put(ctx, d);
  show();
  const out = view.getContext("2d"), WAVE = 1900, FALL = 420, STEP = 45, HIGH = 260;
  const start = it => (it.x + it.w / 2 + it.y + it.h / 2) / (2 * size) * WAVE;
  const ends = order.map(it => start(it) + FALL + it.parts.length * STEP);
  const last = Math.max(...ends);
  let next = 0, t0;
  const frame = now => {
    if (mine !== run) return;
    t0 ??= now;
    const t = now - t0;
    while (next < order.length && ends[next] <= t) { for (const d of order[next].draw) put(ctx, d); next++; }
    out.clearRect(0, 0, w, h); out.drawImage(done, 0, 0);
    for (let i = next; i < order.length; i++) {
      const it = order[i], from = start(it);
      if (it.kind === "road" || it.kind === "bare") { for (const d of it.draw) put(out, d); continue; }
      let part = 0;
      for (const d of it.draw) {
        if (d[3]) { put(out, d); continue; }
        const e = (t - from - part++ * STEP) / FALL;
        if (e <= 0) continue;
        out.globalAlpha = Math.min(1, e * 4);
        put(out, d, e < 1 ? Math.round(HIGH * (1 - e) ** 2.4) : 0);
        out.globalAlpha = 1;
      }
    }
    grow(Math.min(1, t / last));
    if (next < order.length) requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
}

const newSeed = () => Math.floor(Math.random() * 2147483648);
let seed = 1068557444;
$("dock").addEventListener("submit", e => { e.preventDefault(); build(seed = newSeed()); });
for (const id of ["set", "size", "density"]) $(id).addEventListener("change", () => build(seed));
if (matchMedia("(max-width: 1000px)").matches) $("size").value = 60;   // bigger buildings on a small screen
build(seed);

/* ---------- The app's tabs ---------- */
const tabs = [...document.querySelectorAll(".tab")];
const choose = tab => {
  for (const t of tabs) {
    const on = t === tab;
    t.setAttribute("aria-selected", on); t.tabIndex = on ? 0 : -1;
    $(t.getAttribute("aria-controls")).hidden = !on;
  }
};
tabs.forEach((t, i) => {
  t.addEventListener("click", () => choose(t));
  t.addEventListener("keydown", e => {
    const to = { ArrowRight: i + 1, ArrowLeft: i + 2, Home: 0, End: 2 }[e.key];
    if (to === undefined) return;
    e.preventDefault(); choose(tabs[to % 3]); tabs[to % 3].focus();
  });
});
for (const box of document.querySelectorAll(".pieces")) for (let i = 0; i < +box.dataset.count; i++) {
  const n = +box.dataset.from + i, cell = document.createElement("i");
  cell.style.backgroundPosition = `${n % 7 * 100 / 6}% ${Math.floor(n / 7) * 100 / 6}%`;
  box.append(cell);
}

/* ---------- The marked building ---------- */
const PIECES = [["stack-bottom.png", 7], ["stack-middle.png", 10], ["stack-top.png", 3]];
const MARKS = ["marker-gold.png", "marker-diamond.png", "marker-emerald.png"];
Promise.all([...PIECES.map(p => p[0]), ...MARKS].map(name => load(rendered(name)))).then(([bottom, middle, topp, gold, diamond, emerald]) => {
  const c = $("stack").getContext("2d"), W = 28, TW = 6, TH = 3, BH = 8;   // 12 x 6 pixels of ground, 8 of height
  const piece = (img, tall, x, y) => c.drawImage(img, x - 16 - W * TW, y - 16 - tall * BH);   // x, y: its back corner at its foot
  const cube = (face, x, y, bx, bz, by, k = 1) => {
    const px = x + (bx - bz) * TW, py = y + (bx + bz) * TH - by * BH;
    const side = (a, b, cc, d, e, f, dark) => {
      c.save(); c.transform(a, b, cc, d, e, f); c.imageSmoothingEnabled = false; c.drawImage(face, 0, 0, 1, 1);
      if (dark) { c.fillStyle = `rgba(0,0,0,${dark})`; c.fillRect(0, 0, 1, 1); }
      c.restore();
    };
    const w = TW * k, h = TH * k, t = BH * k;
    side(w, h, -w, h, px, py - t, 0);
    side(w, h, 0, t, px - w, py + h - t, .26);
    side(w, -h, 0, t, px, py + 2 * h - t, .14);
  };
  const draw = n => {
    c.clearRect(0, 0, 920, 820);
    const x = 225, foot = 590, gap = 13;   // as marked: three pieces apart, each with its gold and diamond
    let y = 0;
    for (const [img, tall] of [[bottom, 7], [middle, 10], [topp, 3]]) {
      piece(img, tall, x, foot - y * BH);
      cube(gold, x, foot - y * BH, W - 2, 0, 0, 2.4);
      if (!y) cube(emerald, x, foot, W + .6, -.2, 0, 2.4);
      cube(diamond, x, foot - y * BH, 0, W - 2, tall - 1, 2.4);
      y += tall + gap;
    }
    const x2 = 690; y = 0;                  // as placed
    piece(bottom, 7, x2, foot); y = 7;
    for (let i = 0; i < n; i++) { piece(middle, 10, x2, foot - y * BH); y += 10; }
    piece(topp, 3, x2, foot - y * BH);
    $("floors-out").textContent = n;
  };
  $("floors").addEventListener("input", e => draw(+e.target.value));
  draw(+$("floors").value);
});
