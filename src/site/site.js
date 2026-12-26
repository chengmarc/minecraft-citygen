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

/* Where each sprite lands: 4 x 2 pixels of ground and 3 of height to a block, as the app renders a city. Puts what to
   draw on every item, its ground marked true, and returns how far the tallest reaches above the ground's back corner. */
const iso = (bx, bz, y) => [(bx - bz) * 2, bx + bz - y * 3];
function lay(order, { spr, g_off }) {
  let top = 0;
  for (const it of order) {
    it.draw = [];
    if (it.kind !== "road")
      for (let z = it.y; z < it.y + it.h; z++) for (let x = it.x; x < it.x + it.w; x++) it.draw.push([spr.g, ...iso(x * CELL, z * CELL, -g_off), true]);
    for (const [key, y] of it.parts) {
      const s = spr[key];
      if (!s) continue;
      const at = iso(it.bx, it.bz, y);
      it.draw.push([s, ...at, false]);
      top = Math.max(top, -(at[1] + s[5]));
    }
  }
  return top;
}

async function build(seed, animate = true) {
  const mine = ++run, name = $("set").value, size = +$("size").value, density = +$("density").value;
  const [set, atlas] = await loadSet(name);
  if (mine !== run) return;
  const city = planCity(seed, size, density, set), order = backToFront(city);

  const top = lay(order, set);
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

  // From the far corner to the near one the land floats up, streets and all, and what stands on it comes down onto it.
  show();
  const out = view.getContext("2d"), WAVE = 1900, RISE = 520, DEEP = 70, LATE = 180, FALL = 420, STEP = 45, HIGH = 260;
  const start = it => (it.x + it.w / 2 + it.y + it.h / 2) / (2 * size) * WAVE;
  const ends = order.map(it => start(it) + Math.max(RISE, LATE + FALL + it.parts.length * STEP));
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
      if (t <= from) continue;
      let part = 0;
      for (const d of it.draw) {
        if (d[3] || it.kind === "road") {
          const e = Math.min(1, (t - from) / RISE);
          out.globalAlpha = Math.min(1, e * 2.5); put(out, d, -Math.round(DEEP * (1 - e) ** 2.4)); out.globalAlpha = 1;
          continue;
        }
        const e = (t - from - LATE - part++ * STEP) / FALL;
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

/* ---------- One building, a whole city ---------- */
/* One shot: a building stands alone, a tower puts its pieces together and grows to its height, and the camera draws back
   while the city the planner makes of that one building spreads out around it. It plays while it's on screen, a
   building after another until the visitor picks one. */
{
  const canvas = $("scene"), c = canvas.getContext("2d"), picks = [...document.querySelectorAll(".picks button")];
  const GAP = 14, JOIN = 750, GROW = 90, SPREAD = 2300, LAND = 460, PULL = 2900, HOLD = 2600;
  const ease = e => e <= 0 ? 0 : e >= 1 ? 1 : e * e * (3 - 2 * e), fall = e => e <= 0 ? 1 : e >= 1 ? 0 : (1 - e) ** 2.4;
  const world = document.createElement("canvas"), w = world.getContext("2d");   // the city at its own size, before the camera

  /* The city made of one building, the fullest of a few; and the one of them the shot starts on, near the middle and
     with its front in view. */
  const plans = {};
  const plan = async ({ dataset: { id } }) => plans[id] ??= await (async () => {
    const [set, atlas] = await loadSet("modern"), size = innerWidth < 700 ? 34 : 40, mid = size / 2;
    const [, ...entry] = set.cat[id], only = { ...set, cat: { [id]: [1, ...entry] } };
    let best;
    for (let seed = 1; seed <= 40; seed++) {
      const city = planCity(seed, size, 4 + seed % 4, only);   // a big building needs its streets further apart
      for (const it of city.items) if (it.kind === "building" && it.parts[0][0].endsWith("/0")) {
        const score = city.placed.length / size * 20 - Math.hypot(it.x + it.w / 2 - mid, it.y + it.h / 2 - mid);
        if (!best || score > best.score) best = { city, hero: it, score };
      }
    }
    const { city, hero } = best, order = backToFront(city), [wide, deep, ground, tall] = entry, storey = tall.length > 1 ? tall[1] : 0;
    const middles = hero.parts.length > 1 ? hero.parts.length - 2 : 0, height = tall.reduce((a, b) => a + b) + Math.max(0, middles - 1) * storey - ground;
    const hx = hero.x + hero.w / 2, hy = hero.y + hero.h / 2;
    const far = Math.hypot(Math.max(hx, size - hx), Math.max(hy, size - hy));
    const skyline = lay(order, set), top = Math.max(skyline, 3 * (height + 2 * GAP)) + 40, half = size * CELL * 2;
    for (const it of order) it.wait = Math.max(0, Math.hypot(it.x + it.w / 2 - hx, it.y + it.h / 2 - hy) - 2) / far * SPREAD + (it.kind === "road" || it.kind === "bare" ? 0 : 200);
    return { atlas, set, order, hero, size, wide, deep, ground, tall, storey, middles, height, skyline, top, half };
  })();

  function draw(p, t) {
    const { atlas, set, order, hero, wide, deep, ground, tall, storey, middles, height, skyline, top, half } = p;
    const grown = middles ? JOIN + 400 + (middles - 1) * GROW : 1000, out = t - grown - 150;
    world.width = half * 2 + 8; world.height = Math.ceil(top) + half + 40;   // which clears it too
    const ox = half + 4, oy = Math.ceil(top);
    const put = ([s, x, y], drop = 0) => w.drawImage(atlas, s[0], s[1], s[2], s[3], ox + x + s[4], Math.round(oy + y + s[5] - drop), s[2], s[3]);

    for (const it of order) {
      if (it === hero) { subject(); continue; }
      const e = (out - it.wait) / LAND;
      if (e <= 0) continue;
      w.globalAlpha = Math.min(1, e * 3);
      const flat = it.kind === "road" || it.kind === "bare";
      for (const d of it.draw) put(d, flat || d[3] ? -14 * fall(e) : 150 * fall(e));
      w.globalAlpha = 1;
    }

    function subject() {   // the building the shot starts on
      const e = t / LAND;
      if (e <= 0) return;
      w.globalAlpha = Math.min(1, e * 3);
      for (const d of hero.draw) if (d[3]) put(d, -14 * fall(e));
      const apart = 1 - ease((t - JOIN) / 400), id = hero.parts[0][0].slice(0, -3);
      const three = middles > 0, n = three ? Math.min(middles, 1 + Math.max(0, Math.floor((t - JOIN - 400) / GROW) + 1)) : 0;
      const parts = three ? [["b", 0], ...Array(n).fill(["m", 1]), ["t", 2]] : [["w", 0]];
      let y = -ground;
      parts.forEach(([part, i]) => {
        const lift = three ? GAP * apart * i : 0;
        put([set.spr[`${id}${part}/0`], ...iso(hero.bx, hero.bz, y + lift)], 60 * fall(e));
        y += tall[i];
      });
      w.globalAlpha = 1;
    }

    // The camera: from the building, filling the picture, to the whole city.
    const CW = canvas.width, CH = canvas.height, pull = ease(out / PULL), apartHigh = height - Math.max(0, middles - 1) * storey + (middles ? 2 * GAP : 0);
    const rise = ease((t - JOIN) / (grown - JOIN || 1)), tallNow = apartHigh + (height - apartHigh) * rise;
    const near = Math.min(CH * .7 / (Math.max(apartHigh, height) * 3 + wide + deep), CW * .6 / ((wide + deep) * 2)), wideShot = Math.max(CH / (half + skyline) * .97, CW / (half * 2) * .5);
    const S = near * (wideShot / near) ** pull;
    const [ax, ay] = iso(hero.bx + wide / 2, hero.bz + deep / 2, tallNow / 2), by = (half - skyline) / 2;
    const x = ax + (0 - ax) * pull, y = ay + (by - ay) * pull;
    c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, CW, CH);
    c.imageSmoothingEnabled = S < 1; c.imageSmoothingQuality = "high";
    c.drawImage(world, CW / 2 - (ox + x) * S, CH * (.46 + .04 * pull) - (oy + y) * S, world.width * S, world.height * S);
    return out > SPREAD + LAND + 200 + HOLD;
  }

  let now = 0, auto = true, visible = false, run = 0;
  const fit = () => { const k = Math.min(2, devicePixelRatio || 1); canvas.width = canvas.clientWidth * k; canvas.height = canvas.clientHeight * k; };
  const play = async i => {
    const mine = ++run; now = i;
    picks.forEach((b, k) => b.setAttribute("aria-pressed", k === i));
    const p = await plan(picks[i]);
    if (mine !== run) return;
    fit();
    if (still.matches) { draw(p, 1e6); return; }
    let t = 0, last;
    const frame = stamp => {
      if (mine !== run) return;
      if (visible) t += Math.min(50, stamp - (last ?? stamp));   // it waits while it's off the screen
      last = stamp;
      const done = visible ? draw(p, t) : false;
      if (done) { if (auto) play((now + 1) % picks.length); return; }
      requestAnimationFrame(frame);
    };
    draw(p, 0); requestAnimationFrame(frame);
  };
  picks.forEach((b, i) => b.addEventListener("click", () => { auto = false; play(i); }));
  let begun = false;
  new IntersectionObserver(([seen]) => {
    visible = seen.isIntersecting;
    if (visible && !begun) { begun = true; play(0); }
  }, { threshold: .35 }).observe(canvas);
  let shape = "";   // the picture's size on the page: another one starts the shot again
  new ResizeObserver(() => {
    const is = `${canvas.clientWidth} ${canvas.clientHeight}`;
    if (begun && shape && is !== shape) play(now);
    shape = is;
  }).observe(canvas);
}
