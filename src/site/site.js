/* The landing page: the city in the hero, the app's tabs, and the marked building. rendered/ and blocks/ are made by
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
  // The words are the page's, in its language: index.html keeps each line on the list's data-*, with {n} for the number.
  const lang = document.documentElement.lang, words = document.querySelector(".facts").dataset;
  const say = (id, key, n) => $(id).textContent = words[key].replaceAll("{n}", typeof n === "number" ? n.toLocaleString(lang) : n);
  say("f-seed", "seed", String(seed)); say("f-houses", "houses", city.placed.length - marks);
  say("f-marks", "marks", marks); say("f-trees", "trees", count("tree")); say("f-size", "size", size * CELL);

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
/* A few of the modern set's three-piece buildings, drawn from its sprites at twice the city's scale, or less if the
   tallest it can grow wouldn't fit: each block 4 x 2 pixels of ground and 3 of height, times S. Marked on the left,
   placed with its middles on the right, facing two ways. */
const MARKS = ["marker-gold.png", "marker-diamond.png", "marker-emerald.png"];
Promise.all([loadSet("modern"), ...MARKS.map(name => load(new URL(`blocks/${name}`, import.meta.url).href))]).then(([[set, atlas], gold, diamond, emerald]) => {
  const c = $("stack").getContext("2d"), CW = c.canvas.width, CH = c.canvas.height, GAP = 16;
  const picks = [...document.querySelectorAll(".picks button")];
  let id = picks.find(b => b.getAttribute("aria-pressed") === "true").dataset.id;
  const most = () => Math.max(5, set.cat[id][5][1]);   // the most middles it grows to
  const sprite = (key, x, y) => {   // x, y: the piece's back corner at its foot
    const [sx, sy, sw, sh, dx, dy] = set.spr[key];
    c.drawImage(atlas, sx, sy, sw, sh, x + dx, y + dy, sw, sh);
  };
  const cube = (face, x, y, bx, bz, by, k = 2.4) => {   // a marker block, k blocks big, at block bx, bz, by
    const px = x + (bx - bz) * 2, py = y + (bx + bz) - by * 3;
    const side = (a, b, cc, d, e, f, dark) => {
      c.save(); c.transform(a, b, cc, d, e, f); c.drawImage(face, 0, 0, 1, 1);
      if (dark) { c.fillStyle = `rgba(0,0,0,${dark})`; c.fillRect(0, 0, 1, 1); }
      c.restore();
    };
    const w = 2 * k, h = k, t = 3 * k;
    side(w, h, -w, h, px, py - t, 0);
    side(w, h, 0, t, px - w, py + h - t, .26);
    side(w, -h, 0, t, px, py + 2 * h - t, .14);
  };
  const draw = n => {
    const [, w, d, ground, [low, mid, high]] = set.cat[id];
    const apart = low + mid + high + 2 * GAP, placed = low + most() * mid + high, foot = w + d;
    // As big as fits: the tallest of the three columns, at its tallest, and all three side by side.
    const S = Math.min(2, CH / ((Math.max(apart, placed) - ground) * 3 + foot + 24), CW / (6 * foot + 60));
    const across = CW / S, down = CH / S, y0 = down - 14 / S - foot;   // the back corners at ground level
    c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, CW, CH);
    c.setTransform(S, 0, 0, S, 0, 0); c.imageSmoothingEnabled = false;
    const x1 = across * .19 - (w - d);
    let y = -ground;                                        // as marked: three pieces apart, each with its gold and diamond
    for (const [part, tall] of [["b", low], ["m", mid], ["t", high]]) {
      sprite(`b${id}${part}/0`, x1, y0 - y * 3);
      cube(gold, x1, y0, w - 2, 0, y);
      if (part === "b") cube(emerald, x1, y0, w + .6, -.2, y + ground);
      cube(diamond, x1, y0, 0, d - 2, y + tall - 1);
      y += tall + GAP;
    }
    // As placed, twice: facing south, and turned to face east, as the city turns a building to face its street.
    for (const [turn, at] of [[0, .55], [3, .83]]) {
      const x = across * at - (turn % 2 ? d - w : w - d);
      y = -ground;
      sprite(`b${id}b/${turn}`, x, y0 - y * 3); y += low;
      for (let i = 0; i < n; i++) { sprite(`b${id}m/${turn}`, x, y0 - y * 3); y += mid; }
      sprite(`b${id}t/${turn}`, x, y0 - y * 3);
    }
  };
  for (const b of picks) b.addEventListener("click", () => {
    for (const other of picks) other.setAttribute("aria-pressed", other === b);
    id = b.dataset.id; n = Math.min(n, most()); draw(n);
  });
  // It grows a middle piece at a time, up to as many as its stack range allows (5 at least), and back down, while it's
  // on screen; held at 3 for reduced motion.
  let n = 3, up = true, timer = 0;
  const step = () => {
    if (n >= most()) up = false; else if (n <= 1) up = true;
    n += up ? 1 : -1; draw(n);
    timer = setTimeout(step, n === most() || n === 1 ? 800 : 220);
  };
  new IntersectionObserver(([seen]) => {
    clearTimeout(timer);
    if (seen.isIntersecting && !still.matches) timer = setTimeout(step, 700);
  }, { threshold: .4 }).observe(c.canvas);
  draw(n);
});

/* ---------- The language menu ---------- */
/* It opens by itself (<details>); this closes it, by a press anywhere else or Escape. */
const langs = document.querySelector(".langs");
addEventListener("pointerdown", e => { if (!langs.contains(e.target)) langs.open = false; });
langs.addEventListener("keydown", e => { if (e.key === "Escape" && langs.open) { langs.open = false; langs.firstElementChild.focus(); } });
