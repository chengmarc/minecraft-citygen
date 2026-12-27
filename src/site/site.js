/* The landing page: the city in the hero and the pictures behind it, one building
   becoming a city, and the medieval city. rendered/ is made by
   promo/generator/landing_page.py; how a city goes up (CityScene, drawLanding, loadSheet) is ../shared/city.js, as in
   the app. */
import { backToFront, CELL, eachCell, planCity } from "./planner.js";

const rendered = name => new URL(`rendered/${name}`, import.meta.url).href;
const $ = id => document.getElementById(id);
const still = matchMedia("(prefers-reduced-motion: reduce)");

/* ---------- The city ---------- */
const PAD = 12;

/* A building set: what the planner needs to know of its pieces, and their sprites. Asked for again if it failed. */
const sets = {};
const loadSet = name => sets[name] ??= Promise.all([
  fetch(rendered(`city-${name}.json`)).then(r => { if (!r.ok) throw new Error(`${r.url}: ${r.status}`); return r.json(); }),
  loadSheet(rendered(`sprites-${name}.webp`)),
]).catch(error => { delete sets[name]; throw error; });

/* Where each sprite lands: 4 x 2 pixels of ground and 3 of height to a block, as the app renders a city. */
const iso = (bx, bz, y) => [(bx - bz) * 2, bx + bz - y * 3];
/* The middle of an item, in cells. */
const middle = it => [it.x + it.w / 2, it.y + it.h / 2];

/* A planned city as CityScene has it, with `pad` pixels around it, and at least `high` of them above the back corner of
   its ground, which is at ox, oy. `when(item)` is its turn. */
function sceneOf(order, size, { spr, g_off }, { pad, high = 0, when = () => 0 }) {
  const pictures = [], index = new Map(), half = size * CELL * 2;
  let top = 0;
  const put = (list, key, bx, bz, y) => {
    const s = spr[key];
    if (!s) return;
    if (!index.has(key)) index.set(key, pictures.push(s.slice(0, 4)) - 1);
    const [x, foot] = iso(bx, bz, y);
    list.push(index.get(key), x + s[4], foot + s[5]);
    top = Math.max(top, -(foot + s[5]));
  };
  const items = order.map(it => {
    const land = [], parts = [];
    if (it.kind !== "road") eachCell(it, (x, z) => put(land, "g", x * CELL, z * CELL, -g_off));
    for (const [key, y] of it.parts) put(it.kind === "road" ? land : parts, key, it.bx, it.bz, y);
    return [when(it), land, parts];
  });
  const skyline = top, ox = half + pad, oy = Math.ceil(Math.max(top, high)) + pad;
  for (const [, ...lists] of items) for (const list of lists) for (let i = 0; i < list.length; i += 3) { list[i + 1] += ox; list[i + 2] += oy; }
  return { width: 2 * ox, height: oy + half + pad, ox, oy, skyline, pictures, items };
}

const HERO = { rise: 520, deep: 70, late: 180, fall: 420, high: 260, storey: 45 }, WAVE = 1900;
const scenes = new Map();   // the scene in each view

/* A city goes up in `view`, and this is what the planner made of it; nothing if another was asked for meanwhile. */
async function goUp(view, name, seed, size, density) {
  const mine = view.run = (view.run ?? 0) + 1;
  const [set, atlas] = await loadSet(name);
  if (mine !== view.run) return;
  const city = planCity(seed, size, density, set), order = backToFront(city);
  // From the far corner to the near one.
  const plan = sceneOf(order, size, set, { pad: PAD, when: it => (middle(it)[0] + middle(it)[1]) / (2 * size) });
  const began = performance.now();
  scenes.get(view)?.dispose();
  const scene = new CityScene(plan, atlas, () => still.matches ? 1 : (performance.now() - began) / WAVE, { landing: HERO, from: 0, following: { follow: 0, early: 0 } });
  scenes.set(view, scene);
  view.replaceChildren(scene.element);
  view.parentNode.classList.toggle("low", name === "medieval");
  view.style.width = `calc(var(--city) * ${plan.width / (size * CELL * 4)})`;
  return { city, order };
}

async function build(seed) {
  const size = +$("size").value, made = await goUp($("city"), $("set").value, seed, size, +$("density").value);
  if (!made) return;
  const { city, order } = made;
  const count = k => order.filter(it => it.kind === k).length, marks = city.placed.filter(p => p.b.type === 2).length;
  // The words are the page's, in its language: index.html keeps each line on the list's data-*, with {n} for the number.
  const lang = document.documentElement.lang, words = document.querySelector(".facts").dataset;
  const say = (id, key, n) => $(id).textContent = words[key].replaceAll("{n}", typeof n === "number" ? n.toLocaleString(lang) : n);
  say("f-seed", "seed", String(seed)); say("f-houses", "houses", city.placed.length - marks);
  say("f-marks", "marks", marks); say("f-trees", "trees", count("tree")); say("f-size", "size", size * CELL);
}

const newSeed = () => Math.floor(Math.random() * 2147483648);
let seed = 1068557444;
$("dock").addEventListener("submit", e => { e.preventDefault(); build(seed = newSeed()); });
for (const id of ["set", "size", "density"]) $(id).addEventListener("change", () => build(seed));
if (matchMedia("(max-width: 1000px)").matches) $("size").value = 60;   // bigger buildings on a small screen
build(seed);

/* ---------- The pictures behind it ---------- */
/* They change by themselves until the visitor picks one. The first is in the page; the others load after everything
   else, and each fades in over the last. */
{
  const hero = document.querySelector(".home"), first = hero.querySelector(".back"), picks = [...hero.querySelectorAll(".slides button")];
  const photos = picks.map(({ dataset: { photo } }, i) => {
    if (!i) return first;
    const img = first.cloneNode();
    img.fetchPriority = "low";
    for (const name of ["srcset", "src"]) img.dataset[name] = first.getAttribute(name).replaceAll(picks[0].dataset.photo, photo);
    img.removeAttribute("srcset"); img.removeAttribute("src");
    return img;
  });
  const ready = img => { if (!img.src) { img.srcset = img.dataset.srcset; img.src = img.dataset.src; } return img.decode(); };
  let now = 0, asked = 0, timer;
  const show = async i => {
    const mine = ++asked;
    await ready(photos[i]);
    if (mine !== asked || i === now) return;
    now = i;
    picks.forEach((b, k) => b.setAttribute("aria-pressed", k === i));
    [...hero.querySelectorAll(".back")].at(-1).after(photos[i]);
    if (!still.matches) photos[i].animate([{ opacity: 0 }, { opacity: 1 }], { duration: 1600, easing: "ease-in-out" });
  };
  picks.forEach((b, i) => b.addEventListener("click", () => { clearInterval(timer); show(i).catch(() => {}); }));
  const start = () => {
    if (still.matches) return;
    timer = setInterval(() => { if (!document.hidden && scrollY < innerHeight) show((now + 1) % photos.length).catch(() => {}); }, 7000);
  };
  if (document.readyState === "complete") start(); else addEventListener("load", start);
}

/* ---------- The medieval city: it goes up when it's first seen ---------- */
new IntersectionObserver(([seen], watch) => {
  if (!seen.isIntersecting) return;
  watch.disconnect();
  goUp($("medieval"), "medieval", 7, 40, 5);
}, { threshold: .35 }).observe(document.querySelector(".styles"));

/* ---------- One building, a whole city ---------- */
/* One shot: a building stands alone, a tower puts its pieces together and grows to its height, and the camera draws back
   while the city the planner makes of that one building spreads out around it. It plays while it's on screen, a
   building after another until the visitor picks one. */
{
  const canvas = $("scene"), c = canvas.getContext("2d"), picks = [...document.querySelectorAll(".picks button")];
  const GAP = 14, JOIN = 750, GROW = 90, SPREAD = 2300, PULL = 2900, HOLD = 2600;
  const LAND = { rise: 460, deep: 14, late: 0, fall: 460, high: 150, storey: 0 }, ALONE = { ...LAND, high: 60 };
  const TOGETHER = JOIN + 400;   // the pieces have closed up, and it starts to grow
  const mix = (from, to, share) => from + (to - from) * share;
  const ease = e => e <= 0 ? 0 : e >= 1 ? 1 : e * e * (3 - 2 * e);
  const world = document.createElement("canvas"), w = world.getContext("2d");   // the city at its own size, before the camera

  /* The city made of one building, the fullest of a few; and the one of them the shot starts on, near the middle and
     with its front in view. */
  const plans = {};
  const plan = async ({ dataset: { id } }) => plans[id] ??= await (async () => {
    const [set, atlas] = await loadSet("modern"), size = innerWidth < 700 ? 34 : 40, mid = size / 2;
    const [, ...entry] = set.cat[id], only = { ...set, cat: { [id]: [1, ...entry] } };
    const away = (it, x, y) => { const [mx, my] = middle(it); return Math.hypot(mx - x, my - y); };
    let best;
    for (let seed = 1; seed <= 40; seed++) {
      const city = planCity(seed, size, 4 + seed % 4, only);   // a big building needs its streets further apart
      for (const it of city.items) if (it.kind === "building" && it.parts[0][0].endsWith("/0")) {
        const score = city.placed.length / size * 20 - away(it, mid, mid);
        if (!best || score > best.score) best = { city, hero: it, score };
      }
    }
    const { city, hero } = best, order = backToFront(city), [wide, deep, ground, tall] = entry, storey = tall.length > 1 ? tall[1] : 0;
    const middles = hero.parts.length > 1 ? hero.parts.length - 2 : 0, repeats = Math.max(0, middles - 1) * storey, height = tall.reduce((a, b) => a + b) + repeats - ground;
    const [hx, hy] = middle(hero);
    const far = Math.hypot(Math.max(hx, size - hx), Math.max(hy, size - hy));
    const half = size * CELL * 2, scene = sceneOf(order, size, set, { pad: 4, high: 3 * (height + 2 * GAP) + 40 });
    for (const it of order) it.wait = Math.max(0, away(it, hx, hy) - 2) / far * SPREAD + (it.kind === "road" || it.kind === "bare" ? 0 : 200);
    return { atlas, set, order, hero, wide, deep, ground, tall, repeats, middles, height, half, scene };
  })();

  function draw(p, t) {
    const { atlas, set, order, hero, wide, deep, ground, tall, repeats, middles, height, half, scene } = p, { ox, oy, skyline } = scene;
    const grown = middles ? TOGETHER + (middles - 1) * GROW : 1000, out = t - grown - 150;
    world.width = scene.width; world.height = scene.height;   // which clears it too
    const put = (list, i, down, alpha) => {
      const [sx, sy, sw, sh] = scene.pictures[list[i]];
      w.globalAlpha = alpha;
      w.drawImage(atlas, sx, sy, sw, sh, list[i + 1], Math.round(list[i + 2] + down), sw, sh);
    };

    order.forEach((it, i) => {
      if (it === hero) subject(scene.items[i]);
      else if (out > it.wait) drawLanding(scene.items[i], out - it.wait, LAND, put);
    });
    w.globalAlpha = 1;

    function subject([, land]) {   // the building the shot starts on
      if (t <= 0) return;
      const apart = 1 - ease((t - JOIN) / 400), id = hero.parts[0][0].slice(0, -3);
      const three = middles > 0, n = three ? Math.min(middles, 1 + Math.max(0, Math.floor((t - TOGETHER) / GROW) + 1)) : 0;
      const parts = three ? [["b", 0], ...Array(n).fill(["m", 1]), ["t", 2]] : [["w", 0]];
      let y = -ground;
      const pieces = parts.flatMap(([part, i]) => {
        const s = set.spr[`${id}${part}/0`], [x, foot] = iso(hero.bx, hero.bz, y + (three ? GAP * apart * i : 0));
        y += tall[i];
        const known = scene.pictures.findIndex(p => p[0] === s[0] && p[1] === s[1]);
        return [known, ox + x + s[4], oy + foot + s[5]];
      });
      drawLanding([0, land, pieces], t, ALONE, put);
    }

    // The camera: from the building, filling the picture, to the whole city.
    const CW = canvas.width, CH = canvas.height, pull = ease(out / PULL), apartHigh = height - repeats + (middles ? 2 * GAP : 0);
    const rise = ease((t - JOIN) / (grown - JOIN || 1)), tallNow = mix(apartHigh, height, rise);
    const near = Math.min(CH * .7 / (Math.max(apartHigh, height) * 3 + wide + deep), CW * .6 / ((wide + deep) * 2)), wideShot = Math.min(CH / (half + skyline), CW / (half * 2)) * .97;
    const S = near * (wideShot / near) ** pull;
    const [ax, ay] = iso(hero.bx + wide / 2, hero.bz + deep / 2, tallNow / 2), by = (half - skyline) / 2;
    const x = mix(ax, 0, pull), y = mix(ay, by, pull);
    c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, CW, CH);
    c.imageSmoothingEnabled = S < 1; c.imageSmoothingQuality = "high";
    c.drawImage(world, CW / 2 - (ox + x) * S, CH * (.46 + .04 * pull) - (oy + y) * S, world.width * S, world.height * S);
    return out > SPREAD + LAND.fall + 200 + HOLD;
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
