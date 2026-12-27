"""Road network model -- generation and the tile catalogue, with no rendering.

`gen_networks()` builds the seeded network; `iter_placements()` says which tile
goes where. The build stamps it in blocks (`citygen.core.assemble.build_road_grid`),
and its plan draws it (`citygen.core.city_scene`).

Overlay model (big 2x2, small 1x1, mixed 1x2). Two independent Manhattan
networks are generated, then composited:

  * big network   : lives on the COARSE grid (1 coarse cell = 2x2 fine cells),
                    so big roads are 2-cell-wide corridors.
  * small network : lives on the FINE grid (1x1 cells).

Per fine cell the layers combine as:
    big only        -> big corridor
    small only      -> small road
    big AND small   -> MIXED.  A 1-wide small road crossing a 2-wide big
                       corridor overlaps exactly 2 fine cells, i.e. a 1x2
                       piece:  2x2(big) n 1x1(small) = 1x2(mixed).

Stamping order: big corridors, pure small roads, then mixed junctions over the
crossed half of a big tile. The mixed art carries the same big
road through its centre as the big tile beneath it, so the overlay is seamless.

Two rules, both enforced by construction (see gen_networks):
  1. A small road never sits inside a big footprint except as a mixed crossing,
     so no small dead-end ever lands in the corner of a 2x2 big tile.
  2. A small road never runs collinear along a big corridor ("big wins"); the
     only overlaps are transverse crossings.
"""

from __future__ import annotations

import random
from typing import NamedTuple

# direction unit vectors, clockwise from north
DIRS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
_ORDER = "NESW"


class Placement(NamedTuple):
    prefix: str     # the tile's, as in BIG_TILES and the rest
    rotation: int   # quarter turns clockwise from its base orientation
    fx: int         # its first fine cell
    fy: int


class RoadNetwork(NamedTuple):
    """The roads of one city. A line is a row or column of the big network's coarse grid or the small one's fine grid,
    with the first and last cell it runs through."""
    fine: int     # the city's edge in fine cells, and in coarse ones
    coarse: int
    big_rows: dict[int, tuple[int, int]]
    big_cols: dict[int, tuple[int, int]]
    small_rows: dict[int, tuple[int, int]]
    small_cols: dict[int, tuple[int, int]]
    big_cells: set[tuple[int, int]]        # coarse
    big_fine_cells: set[tuple[int, int]]   # the same in fine cells
    small_cells: set[tuple[int, int]]
    road_cells: set[tuple[int, int]]       # both networks', in fine cells


# Each entry maps a base connection set -> asset name. A connection is
# (direction, size) with size "b" (big) or "s" (small). Any real orientation is
# obtained by rotating the base clockwise; the lookup records the quarter-turns,
# and the preview renderer and schematic stamper rotate the asset to match.
BIG_TILES = [
    (frozenset({("N", "b"), ("S", "b")}), "02_big_2x2_I"),
    (frozenset({("N", "b"), ("S", "b"), ("E", "b"), ("W", "b")}), "05_big_2x2_X"),
    (frozenset({("S", "b"), ("E", "b"), ("W", "b")}), "04_big_2x2_T"),
    (frozenset({("N", "b"), ("E", "b")}), "03_big_2x2_L"),
    (frozenset({("S", "b")}), "01_big_2x2_deadend"),
]
SMALL_TILES = [
    (frozenset({("N", "s"), ("S", "s")}), "07_small_1x1_I"),
    (frozenset({("S", "s"), ("E", "s"), ("W", "s")}), "09_small_1x1_T"),
    (frozenset({("N", "s"), ("S", "s"), ("E", "s"), ("W", "s")}), "10_small_1x1_X"),
    (frozenset({("S", "s")}), "06_small_1x1_deadend"),
    (frozenset({("N", "s"), ("E", "s")}), "08_small_1x1_L"),
]
MIXED_TILES = [
    (frozenset({("S", "s"), ("E", "b"), ("W", "b")}), "13_mix_1x2_T_big_main"),
    (frozenset({("S", "b"), ("E", "s"), ("W", "s")}), "12_mix_1x2_T_small_main"),
    (frozenset({("N", "b"), ("S", "b"), ("E", "s"), ("W", "s")}), "14_mix_1x2_X"),
    (frozenset({("N", "b"), ("E", "s")}), "11_mix_1x2_L"),
]


_TILES_BY_LAYER = {"big": BIG_TILES, "small": SMALL_TILES, "mixed": MIXED_TILES}


def iter_tile_catalogue():
    """Yield ``(layer, base_ports, tile_name)`` for every road tile, in layer order."""
    for layer, catalogue in _TILES_BY_LAYER.items():
        for base, name in catalogue:
            yield layer, base, name


def rot_ports(ports, k):
    return frozenset((_ORDER[(_ORDER.index(d) + k) % 4], size) for d, size in ports)


def _compile_tile_lookup():
    """``{ports: (prefix, rotation)}``. No two layers share a set of ports."""
    lookup = {}
    for _layer, base, name in iter_tile_catalogue():
        for k in range(4):
            lookup.setdefault(rot_ports(base, k), (name[:2], k))
    return lookup


_TILE_BY_PORTS = _compile_tile_lookup()


# --- The lines


def _generate_avenues(rng, step, lo, hi):
    """Big avenues on the coarse grid, evenly spaced with a little jitter."""
    out = []
    for a in sorted({min(hi, max(lo, a + rng.randint(-1, 1))) for a in range(lo, hi + 1, step)}):
        if not out or a - out[-1] >= 2:
            out.append(a)
    return out


def _generate_streets(avenues, coarse, algo):
    """Small streets that keep clear of the avenues running the same way, and of each other."""
    kept = []
    for v in range(algo.pad_small, 2 * coarse - algo.pad_small):
        if v // 2 in (0, coarse - 1):
            continue
        if any(max(2 * a - v, v - (2 * a + 1)) < algo.gap_mixed for a in avenues):
            continue
        if kept and v - kept[-1] < algo.gap_small:
            continue                       # keep streets from clumping
        kept.append(v)
    return kept


def _make_corners(rng, rows, cols, size, count):
    """Force L-corners by terminating a row and a column at their intersection."""
    candidates = [r for r in rows if 3 <= r <= size - 4]
    free = [c for c in cols if 3 <= c <= size - 4]
    rng.shuffle(candidates)
    for row in candidates[:min(count, len(free))]:
        col = rng.choice(free)
        rows[row] = (0, col) if rng.random() < 0.5 else (col, size - 1)
        cols[col] = (0, row) if rng.random() < 0.5 else (row, size - 1)
        free.remove(col)


def _make_tees(rng, specs, size, count):
    """Truncate full-span lines into real T-intersections. Each of ``specs`` is ``(lines, the lines across them, where
    else they may stop)``."""
    full = (0, size - 1)
    span_min = size * 2 // 5
    candidates = [(lines, line, across, extra) for lines, across, extra in specs for line in lines]
    rng.shuffle(candidates)
    made = 0
    for lines, line, across, extra in candidates:
        if made >= count:
            break
        if lines[line] != full:                     # already a corner/tee
            continue
        for stops in ([q for q in across if across[q] == full], [*across, *extra]):
            inner = [s for s in stops if 0 < s < size - 1]
            options = [(s, size - 1) for s in inner if s <= size - 1 - span_min] + [(0, s) for s in inner if s >= span_min]
            if options:
                lines[line] = rng.choice(options)
                made += 1
                break


def _generate_big_network(rng, coarse, algo):
    lo, hi = algo.pad_big, coarse - 1 - algo.pad_big
    rows = dict.fromkeys(_generate_avenues(rng, algo.gap_big, lo, hi), (0, coarse - 1))
    cols = dict.fromkeys(_generate_avenues(rng, algo.gap_big, lo, hi), (0, coarse - 1))
    _make_corners(rng, rows, cols, coarse, algo.n_big_corners)
    _make_tees(rng, [(rows, cols, ()), (cols, rows, ())], coarse, algo.n_big_tees)
    return rows, cols


def _generate_small_network(rng, coarse, algo, big_rows, big_cols):
    fine = 2 * coarse
    rows = dict.fromkeys(_generate_streets(big_rows, coarse, algo), (0, fine - 1))
    cols = dict.fromkeys(_generate_streets(big_cols, coarse, algo), (0, fine - 1))

    def edges(avenues):
        return sorted({2 * a - 1 for a in avenues} | {2 * a + 2 for a in avenues})

    # Small-street ends snap to a big corridor edge (mixed T) or a
    # perpendicular small street (small T).
    _make_corners(rng, rows, cols, fine, algo.n_small_corners)
    _make_tees(rng, [(rows, cols, edges(big_cols)), (cols, rows, edges(big_rows))], fine, algo.n_small_tees)
    return rows, cols


def _line_cells(rows, cols):
    return ({(x, y) for y, (start, end) in rows.items() for x in range(start, end + 1)}
            | {(x, y) for x, (start, end) in cols.items() for y in range(start, end + 1)})


def gen_networks(seed, algo):
    """The seeded road network, sized and shaped by ``algo``'s knobs. An odd size is rounded down, so coarse cells tile
    it."""
    rng = random.Random(seed)
    coarse = algo.fine // 2
    big_rows, big_cols = _generate_big_network(rng, coarse, algo)
    small_rows, small_cols = _generate_small_network(rng, coarse, algo, big_rows, big_cols)
    big_cells = _line_cells(big_rows, big_cols)
    big_fine_cells = {(2 * cx + dx, 2 * cy + dy) for cx, cy in big_cells for dx in (0, 1) for dy in (0, 1)}
    small_cells = _line_cells(small_rows, small_cols)
    return RoadNetwork(
        2 * coarse, coarse, big_rows, big_cols, small_rows, small_cols,
        big_cells, big_fine_cells, small_cells, big_fine_cells | small_cells,
    )


# --- The tiles


def _big_ports(net, cx, cy):
    return {(d, "b") for d, (dx, dy) in DIRS.items() if (cx + dx, cy + dy) in net.big_cells}


def _small_ports(net, fx, fy):
    ports = set()
    for d, (dx, dy) in DIRS.items():
        cell = fx + dx, fy + dy
        if cell in net.big_fine_cells:
            # feeds into a big corridor along its own axis -> mixed handles it,
            # but the small tile still needs a stub pointing that way
            joined = fy in net.small_rows if d in "EW" else fx in net.small_cols
        else:
            joined = cell in net.small_cells
        if joined:
            ports.add((d, "s"))
    return ports


def _mixed_ports(net, block, arms):
    """The avenue through coarse cell ``block``, and the street's ``arms`` (``{direction: fine cell}``) that reach it."""
    street = {(d, "s") for d, cell in arms.items() if cell in net.small_cells}
    return _big_ports(net, *block) | street if street and block in net.big_cells else set()


def _iter_ports(net):
    """``(ports, fx, fy)`` of everywhere a tile may go."""
    for cy in range(net.coarse):
        for cx in range(net.coarse):
            if (cx, cy) in net.big_cells:
                yield _big_ports(net, cx, cy), 2 * cx, 2 * cy
    streets = net.small_cells - net.big_fine_cells
    for fy in range(net.fine):
        for fx in range(net.fine):
            if (fx, fy) in streets:
                yield _small_ports(net, fx, fy), fx, fy
    for fy in net.small_rows:        # E-W street x N-S avenue
        for cx in net.big_cols:
            yield _mixed_ports(net, (cx, fy // 2), {"E": (2 * cx + 2, fy), "W": (2 * cx - 1, fy)}), 2 * cx, fy
    for fx in net.small_cols:        # N-S street x E-W avenue
        for cy in net.big_rows:
            yield _mixed_ports(net, (fx // 2, cy), {"N": (fx, 2 * cy - 1), "S": (fx, 2 * cy + 2)}), fx, 2 * cy


def iter_placements(net):
    """Yield every tile's :class:`Placement`, in the order to stamp them: a crossing goes over the avenue's tile."""
    for ports, fx, fy in _iter_ports(net):
        found = _TILE_BY_PORTS.get(frozenset(ports))
        if found:
            yield Placement(*found, fx, fy)
