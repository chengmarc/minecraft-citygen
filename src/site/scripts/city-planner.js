/* The app's own city planner (../../citygen/core/road_network.py, city_layout.py and assemble.py's lot fill), in
   JavaScript: the same seed and settings give the same roads, buildings, heights and trees, down to Python's random
   numbers. Python is the original: change it there first, then here. tests/test_site_planner.py compares the two. */
class PyRandom {
  constructor(seed) {
    const key = [];
    do { key.push(seed % 4294967296 >>> 0); seed = Math.floor(seed / 4294967296); } while (seed);
    const mt = this.mt = new Uint32Array(624); this.i = 624;
    mt[0] = 19650218;
    for (let i = 1; i < 624; i++) { const p = mt[i-1] ^ (mt[i-1] >>> 30); mt[i] = Math.imul(1812433253, p) + i; }
    let i = 1, j = 0;
    for (let k = Math.max(624, key.length); k; k--) {
      const p = mt[i-1] ^ (mt[i-1] >>> 30);
      mt[i] = (mt[i] ^ Math.imul(p, 1664525)) + key[j] + j;
      if (++i >= 624) { mt[0] = mt[623]; i = 1; }
      if (++j >= key.length) j = 0;
    }
    for (let k = 623; k; k--) {
      const p = mt[i-1] ^ (mt[i-1] >>> 30);
      mt[i] = (mt[i] ^ Math.imul(p, 1566083941)) - i;
      if (++i >= 624) { mt[0] = mt[623]; i = 1; }
    }
    mt[0] = 0x80000000;
  }
  next() {
    const mt = this.mt;
    if (this.i >= 624) {
      for (let k = 0; k < 624; k++) {
        const y = (mt[k] & 0x80000000) | (mt[(k+1) % 624] & 0x7fffffff);
        mt[k] = mt[(k+397) % 624] ^ (y >>> 1) ^ (y & 1 ? 0x9908b0df : 0);
      }
      this.i = 0;
    }
    let y = mt[this.i++];
    y ^= y >>> 11; y ^= (y << 7) & 0x9d2c5680; y ^= (y << 15) & 0xefc60000; y ^= y >>> 18;
    return y >>> 0;
  }
  below(n) { const k = 32 - Math.clz32(n); let r; do r = this.next() >>> (32 - k); while (r >= n); return r; }
  int(a, b) { return a + this.below(b - a + 1); }
  pick(list) { return list[this.below(list.length)]; }
  random() { const a = this.next() >>> 5, b = this.next() >>> 6; return (a * 67108864 + b) / 9007199254740992; }
  shuffle(list) { for (let i = list.length - 1; i > 0; i--) { const j = this.below(i + 1); [list[i], list[j]] = [list[j], list[i]]; } }
}

const range = (a, b, step = 1) => { const out = []; for (let i = a; i < b; i += step) out.push(i); return out; };
/* Call `visit` with every cell of a rectangle. */
export const eachCell = ({ x, y, w, h }, visit) => { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) visit(i, j); };
const sortNum = list => [...new Set(list)].sort((a, b) => a - b);

function roadNetwork(seed, fine, gapMixed) {
  const rng = new PyRandom(seed), coarse = fine / 2, five = 5;

  const avenues = () => {
    const lo = five, hi = coarse - 1 - five, out = [];
    const base = sortNum(range(lo, hi + 1, five).map(a => Math.min(hi, Math.max(lo, a + rng.int(-1, 1)))));
    for (const a of base) if (!out.length || a - out.at(-1) >= 2) out.push(a);
    return out;
  };
  const spans = (lines, size) => new Map(lines.map(l => [l, [0, size - 1]]));
  const corners = (rows, cols, rowsExt, colsExt, size) => {
    const inside = v => v >= 3 && v <= size - 4, rs = rows.filter(inside), cs = cols.filter(inside), used = new Set();
    rng.shuffle(rs);
    let made = 0;
    for (const row of rs) {
      if (made >= five) break;
      const free = cs.filter(c => !used.has(c));
      if (!free.length) break;
      const col = rng.pick(free);
      rowsExt.set(row, rng.random() < 0.5 ? [0, col] : [col, size - 1]);
      colsExt.set(col, rng.random() < 0.5 ? [0, row] : [row, size - 1]);
      used.add(col); made++;
    }
  };
  const isFull = (span, size) => span[0] === 0 && span[1] === size - 1;
  const tees = (specs, size) => {
    const spanMin = Math.floor(size * 2 / 5);
    const cands = specs.flatMap(([own, lines, perp, extra]) => lines.map(line => [own, line, perp, extra]));
    rng.shuffle(cands);
    let made = 0;
    for (const [own, line, perp, extra] of cands) {
      if (made >= five) break;
      if (!isFull(own.get(line), size)) continue;
      const all = [...perp.keys()];
      for (const stops of [all.filter(q => isFull(perp.get(q), size)), [...all, ...extra]]) {
        const inner = stops.filter(s => s > 0 && s < size - 1);
        const options = [...inner.filter(s => s <= size - 1 - spanMin).map(s => [s, 0]), ...inner.filter(s => s >= spanMin).map(s => [s, 1])];
        if (options.length) {
          const [s, high] = rng.pick(options);
          own.set(line, high ? [0, s] : [s, size - 1]);
          made++;
          break;
        }
      }
    }
  };
  const bigRows = avenues(), bigCols = avenues(), bigRowsExt = spans(bigRows, coarse), bigColsExt = spans(bigCols, coarse);
  corners(bigRows, bigCols, bigRowsExt, bigColsExt, coarse);
  tees([[bigRowsExt, bigRows, bigColsExt, []], [bigColsExt, bigCols, bigRowsExt, []]], coarse);

  const streets = bands => {
    const kept = [];
    for (let v = five; v <= fine - 1 - five; v++) {
      const c = v >> 1;
      if (c === 0 || c === coarse - 1) continue;
      if (bands.some(b => (v < 2*b ? 2*b - v : v > 2*b + 1 ? v - 2*b - 1 : 0) < gapMixed)) continue;
      if (kept.length && v - kept.at(-1) < five) continue;
      kept.push(v);
    }
    return kept;
  };
  const smallRows = streets(bigRows), smallCols = streets(bigCols);
  const edges = bands => sortNum(bands.flatMap(b => [2*b - 1, 2*b + 2]));
  const smallRowsExt = spans(smallRows, fine), smallColsExt = spans(smallCols, fine);
  corners(smallRows, smallCols, smallRowsExt, smallColsExt, fine);
  tees([[smallRowsExt, smallRows, smallColsExt, edges(bigCols)], [smallColsExt, smallCols, smallRowsExt, edges(bigRows)]], fine);

  const on = (x, y, rowsExt, colsExt) => {
    const r = rowsExt.get(y), c = colsExt.get(x);
    return !!(r && r[0] <= x && x <= r[1]) || !!(c && c[0] <= y && y <= c[1]);
  };
  const big = (x, y) => x >= 0 && y >= 0 && x < coarse && y < coarse && on(x, y, bigRowsExt, bigColsExt);
  const bigFine = (x, y) => big(x >> 1, y >> 1);
  const small = (x, y) => x >= 0 && y >= 0 && x < fine && y < fine && on(x, y, smallRowsExt, smallColsExt);
  return { fine, coarse, big, bigFine, small, road: (x, y) => bigFine(x, y) || small(x, y), bigRows, bigCols, smallRows, smallCols };
}

const DIRS = { N: [0, -1], E: [1, 0], S: [0, 1], W: [-1, 0] };
/* Each road tile by its connections, in any of its turns: {layer: {connections: [tile, quarter turns clockwise]}}. A
   set's `tiles` has them as they were built, from the app's own table; upper case is an avenue. */
function roadLookup(tiles) {
  const lookup = {};
  for (const layer in tiles) {
    lookup[layer] = {};
    for (const [name, ports] of tiles[layer]) for (let k = 0; k < 4; k++) {
      const turned = [...ports].map(p => { const around = "NESW".includes(p) ? "NESW" : "nesw"; return around[(around.indexOf(p) + k) % 4]; });
      lookup[layer][turned.sort().join("")] ??= [name, k];
    }
  }
  return lookup;
}

function roadTiles(net, tiles) {
  const lookup = roadLookup(tiles), { fine, coarse, big, bigFine, small } = net, out = [];
  const put = (layer, ports, x, y, w, h) => { const t = lookup[layer][ports.sort().join("")]; if (t) out.push({ key: `r${t[0]}/${t[1]}`, x, y, w, h }); };
  const bigPorts = (x, y) => Object.keys(DIRS).filter(d => big(x + DIRS[d][0], y + DIRS[d][1]));
  for (let y = 0; y < coarse; y++) for (let x = 0; x < coarse; x++) if (big(x, y)) put("big", bigPorts(x, y), 2*x, 2*y, 2, 2);
  for (let y = 0; y < fine; y++) for (let x = 0; x < fine; x++) if (small(x, y) && !bigFine(x, y))
    put("small", Object.keys(DIRS).filter(d => {
      const nx = x + DIRS[d][0], ny = y + DIRS[d][1];
      return bigFine(nx, ny) ? ("EW".includes(d) ? net.smallRows.includes(y) : net.smallCols.includes(x)) : small(nx, ny);
    }).map(d => d.toLowerCase()), x, y, 1, 1);
  const mixed = (cx, cy, arms, x, y, w, h) => {
    if (!big(cx, cy)) return;
    const present = arms.filter(([, nx, ny]) => small(nx, ny)).map(a => a[0]);
    if (present.length) put("mixed", [...bigPorts(cx, cy), ...present], x, y, w, h);
  };
  for (const y of net.smallRows) for (const c of net.bigCols) mixed(c, y >> 1, [["e", 2*c + 2, y], ["w", 2*c - 1, y]], 2*c, y, 2, 1);
  for (const x of net.smallCols) for (const r of net.bigRows) mixed(x >> 1, r, [["n", x, 2*r - 1], ["s", x, 2*r + 2]], x, 2*r, 1, 2);
  return out;
}

export const CELL = 9;
const TURNS = { S: 0, W: 1, N: 2, E: 3 };

/* Landmarks along the avenues first, each once, then ordinary buildings along every street. */
function placeBuildings(seed, net, catalog) {
  const n = net.fine, rng = new PyRandom(seed * 7 + 1), at = (x, y) => y * n + x;
  const road = new Uint8Array(n * n), free = new Uint8Array(n * n), avenue = new Uint8Array(n * n);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    road[at(x, y)] = net.road(x, y); avenue[at(x, y)] = net.bigFine(x, y); free[at(x, y)] = !road[at(x, y)];
  }
  const inside = (x, y) => x >= 0 && y >= 0 && x < n && y < n;
  const buildings = Object.entries(catalog).map(([id, [type, w, d]]) => ({ id, type, w, d, fw: Math.ceil(w / CELL), fd: Math.ceil(d / CELL) }))
    .sort((a, b) => b.w * b.d - a.w * a.d || b.fw * b.fd - a.fw * a.fd || b.fw - a.fw || b.fd - a.fd || (b.id > a.id ? 1 : -1));
  const footprint = (x, y, f, { fw, fd }) =>
    f === "N" ? [x, y, fw, fd] : f === "S" ? [x, y - fd + 1, fw, fd] : f === "E" ? [x - fd + 1, y, fd, fw] : [x, y, fd, fw];
  const fits = ([x, y, w, h]) => {
    if (x < 0 || y < 0 || x + w > n || y + h > n) return false;
    for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) if (!free[at(i, j)]) return false;
    return true;
  };
  const placed = [];
  const place = (b, facing, rect) => {
    const [x, y, w, h] = rect, cells = { x, y, w, h };
    eachCell(cells, (i, j) => { free[at(i, j)] = 0; });
    placed.push({ b, facing, ...cells });
  };

  const runs = () => {   // unbroken stretches of free cells along an avenue, longest first
    const out = [];
    for (const f of "NESW") {
      const [dx, dy] = DIRS[f], flat = dy !== 0;
      for (let a = 0; a < n; a++) {
        let run = null;
        for (let b = 0; b <= n; b++) {
          const x = flat ? b : a, y = flat ? a : b;
          if (b < n && free[at(x, y)] && inside(x + dx, y + dy) && avenue[at(x + dx, y + dy)]) { if (!run) out.push({ f, cells: run = [] }); run.push([x, y]); }
          else run = null;
        }
      }
    }
    return out.sort((p, q) => q.cells.length - p.cells.length || p.cells[0][1] - q.cells[0][1] || p.cells[0][0] - q.cells[0][0] || (p.f < q.f ? -1 : 1));
  };
  const gap = (a, p) => Math.max(a[0] - (p.x + p.w - 1), p.x - (a[0] + a[2] - 1), a[1] - (p.y + p.h - 1), p.y - (a[1] + a[3] - 1), 0);
  for (const b of buildings.filter(b => b.type === 2)) {
    search: for (const { f, cells } of runs()) for (const [x, y] of cells) {
      const rect = footprint(x, y, f, b);
      if (fits(rect) && placed.every(p => gap(rect, p) >= 5)) { place(b, f, rect); break search; }
    }
  }

  const houses = buildings.filter(b => b.type === 1), seen = new Uint8Array(n * n);
  for (let s = 0; s < n * n; s++) {
    if (road[s] || seen[s]) continue;
    const lot = [s]; seen[s] = 1;
    for (let q = 0; q < lot.length; q++) for (const f in DIRS) {
      const x = lot[q] % n + DIRS[f][0], y = (lot[q] / n | 0) + DIRS[f][1];
      if (inside(x, y) && !road[at(x, y)] && !seen[at(x, y)]) { seen[at(x, y)] = 1; lot.push(at(x, y)); }
    }
    for (const f of "NESW") {
      const [dx, dy] = DIRS[f];
      const order = { N: (a, b) => a[1] - b[1] || a[0] - b[0], S: (a, b) => b[1] - a[1] || a[0] - b[0], E: (a, b) => b[0] - a[0] || a[1] - b[1], W: (a, b) => a[0] - b[0] || a[1] - b[1] }[f];
      const front = lot.filter(c => free[c]).map(c => [c % n, c / n | 0]).filter(([x, y]) => inside(x + dx, y + dy) && road[at(x + dx, y + dy)]).sort(order);
      for (const [x, y] of front) {
        if (!free[at(x, y)]) continue;
        const options = [];
        for (const b of houses) { const rect = footprint(x, y, f, b); if (fits(rect) && options.push([b, rect]) === 5) break; }
        if (options.length) { const [b, rect] = rng.pick(options); place(b, f, rect); }
      }
    }
  }
  return placed;
}

/* Everything to draw, as sprites on the cell grid. */
export function planCity(seed, fine, gapMixed, set) {
  const net = roadNetwork(seed, fine, gapMixed), n = fine, placed = placeBuildings(seed, net, set.cat);
  const heights = new PyRandom(seed * 7 + 2), props = new PyRandom(seed * 7 + 3), taken = new Uint8Array(n * n), items = [];
  for (const p of placed) {
    const [, width, depth, ground, pieces, stack] = set.cat[p.b.id], k = TURNS[p.facing];
    const middles = pieces.length === 3 ? heights.int(...stack) : 0;
    const w = k % 2 ? depth : width, d = k % 2 ? width : depth;
    const spareX = p.w * CELL - w, spareZ = p.h * CELL - d;
    const bx = p.x * CELL + (p.facing === "E" ? spareX : p.facing === "W" ? 0 : spareX >> 1);
    const bz = p.y * CELL + (p.facing === "S" ? spareZ : p.facing === "N" ? 0 : spareZ >> 1);
    const parts = []; let y = -ground;
    if (pieces.length === 1) parts.push([`b${p.b.id}w/${k}`, y]);
    else {
      parts.push([`b${p.b.id}b/${k}`, y]); y += pieces[0];
      for (let i = 0; i < middles; i++) { parts.push([`b${p.b.id}m/${k}`, y]); y += pieces[1]; }
      parts.push([`b${p.b.id}t/${k}`, y]);
    }
    items.push({ kind: "building", x: p.x, y: p.y, w: p.w, h: p.h, bx, bz, parts });
    for (let z = bz / CELL | 0; z * CELL < bz + d; z++) for (let x = bx / CELL | 0; x * CELL < bx + w; x++) taken[z * n + x] = 1;
  }
  const roads = new Map();   // by cell: a crossing's tile replaces the avenue's under it
  const oneCell = (kind, x, y, key, off) => ({ kind, x, y, w: 1, h: 1, bx: x * CELL, bz: y * CELL, parts: [[key, -off]] });
  for (const t of roadTiles(net, set.tiles))
    eachCell(t, (x, y) => roads.set(y * n + x, oneCell("road", x, y, `${t.key}/${x - t.x}${y - t.y}`, set.road_off)));
  items.push(...roads.values());
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    if (net.road(x, y) || taken[y * n + x]) continue;
    const f = props.below(set.fill_off.length), k = props.int(0, 3);
    items.push(oneCell("tree", x, y, `f${f}/${k}`, set.fill_off[f]));
  }
  return { n, items, placed, taken };
}

/* What has to be drawn before what: an item goes after everything in the cells behind it. */
export function backToFront(city) {
  const { n, items, taken } = city, owner = new Array(n * n), out = [];
  for (const it of items) eachCell(it, (x, z) => { owner[z * n + x] = it; });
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
