"""Which building goes where, for the city on show and the one that's built.

The generator is intentionally simple:
  - roads define legal/non-legal cells
  - buildings snap to the 9-block fine-cell grid
  - landmarks (type 2) go first, along big-road frontage: each is tried once, largest footprint first
  - ordinary buildings (type 1) fill the remaining frontage, each picked randomly among the top fitting ones
  - banned building IDs never enter the catalog
"""

from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass, field
from itertools import islice
from typing import NamedTuple

from citygen.core.road_network import DIRS
from citygen.settings import CELL

_FACE_K = {"S": 0, "W": 1, "N": 2, "E": 3}

# Independent random streams derived from one city seed. Whatever draws the same
# decision must draw it from the same stream, or the plan and the build diverge.
_PLACEMENT_STREAM = 1
_STACK_HEIGHT_STREAM = 2
_FILLER_STREAM = 3


def _seeded_rng(seed, stream):
    return random.Random(seed * 7 + stream)


def stack_height_rng(seed):
    """The stream each stacked building's height is drawn from."""
    return _seeded_rng(seed, _STACK_HEIGHT_STREAM)


def filler_rng(seed):
    """The stream each empty lot cell's fill prop is drawn from."""
    return _seeded_rng(seed, _FILLER_STREAM)


@dataclass(slots=True)
class Building:
    num: str
    type: int
    width: int   # in blocks
    depth: int
    fw: int = field(init=False)   # in fine cells
    fd: int = field(init=False)

    def __post_init__(self):
        self.fw = math.ceil(self.width / CELL)
        self.fd = math.ceil(self.depth / CELL)


class PlacementRect(NamedTuple):
    """The fine cells a building takes."""
    x0: int
    y0: int
    cols: int
    rows: int

    def cells(self):
        return [(self.x0 + i, self.y0 + j) for i in range(self.cols) for j in range(self.rows)]


class CityPlacement(NamedTuple):
    building: Building
    facing: str
    rect: PlacementRect


def _building_id(text):
    """A building's catalog key, however the user typed it: ``1`` is ``001``."""
    return f"{int(text):03d}" if text.isdigit() else text


def _load_buildings(catalog, banned):
    """The catalog's buildings but the banned ones, largest first."""
    banned = {_building_id(text) for text in banned}
    buildings = [Building(num, entry["type"], *entry["size"]) for num, entry in catalog.items() if num not in banned]
    return sorted(buildings, key=lambda b: (b.width * b.depth, b.fw * b.fd, b.fw, b.fd, b.num), reverse=True)


def _footprint(x, y, facing, building):
    """The cells ``building`` takes with its front at a cell, facing the road ``facing`` of it."""
    fw, fd = building.fw, building.fd
    if facing == "N":
        return PlacementRect(x, y, fw, fd)
    if facing == "S":
        return PlacementRect(x, y - fd + 1, fw, fd)
    if facing == "E":
        return PlacementRect(x - fd + 1, y, fd, fw)
    return PlacementRect(x, y, fd, fw)


def _distance(a, b):
    dx = max(b.x0 - (a.x0 + a.cols - 1), a.x0 - (b.x0 + b.cols - 1), 0)
    dy = max(b.y0 - (a.y0 + a.rows - 1), a.y0 - (b.y0 + b.rows - 1), 0)
    return max(dx, dy)


def seat(placement, width, depth):
    """How a ``width`` x ``depth`` building is drawn or stamped at ``placement``: ``(quarter_turns, (x, z))``, the
    clockwise turns that face it, and the block offset of its turned footprint's corner: against its road, and centred
    along it."""
    facing, rect = placement.facing, placement.rect
    turns = _FACE_K[facing]
    if turns % 2:
        width, depth = depth, width
    spare_x, spare_z = rect.cols * CELL - width, rect.rows * CELL - depth
    x = {"W": 0, "E": spare_x}.get(facing, spare_x // 2)
    z = {"N": 0, "S": spare_z}.get(facing, spare_z // 2)
    return turns, (rect.x0 * CELL + x, rect.y0 * CELL + z)


def _find_lots(road_cells, fine):
    """The cells with no road, by the blocks the roads cut them into."""
    unseen = {(x, y) for y in range(fine) for x in range(fine)} - road_cells
    lots = []
    for y in range(fine):
        for x in range(fine):
            if (x, y) not in unseen:
                continue
            unseen.remove((x, y))
            queue, lot = deque([(x, y)]), set()
            while queue:
                cx, cy = queue.popleft()
                lot.add((cx, cy))
                for dx, dy in DIRS.values():
                    cell = cx + dx, cy + dy
                    if cell in unseen:
                        unseen.remove(cell)
                        queue.append(cell)
            lots.append(lot)
    return lots


def _frontage(cells, facing, road_cells):
    """Those of ``cells`` with a road ``facing`` of them."""
    dx, dy = DIRS[facing]
    return [(x, y) for x, y in cells if (x + dx, y + dy) in road_cells]


def _frontage_runs(cells, road_cells):
    """The unbroken stretches of frontage, as ``(facing, cells)``, longest first."""
    runs = []
    for facing in DIRS:
        def along(cell):   # (which line it's on, where on it)
            return (cell[1], cell[0]) if facing in "NS" else cell

        run = []
        for cell in sorted(_frontage(cells, facing, road_cells), key=along):
            line, at = along(cell)
            if not run or along(run[-1]) != (line, at - 1):
                run = []
                runs.append((facing, run))
            run.append(cell)
    return sorted(runs, key=lambda item: (-len(item[1]), item[1][0][1], item[1][0][0], item[0]))


def _place_landmarks(free, avenue_cells, landmarks, spacing):
    """Place each landmark at most once, on the longest frontage it fits, ``spacing`` cells from the others. Takes its
    cells out of ``free``."""
    placed = []
    for building in landmarks:
        spots = ((facing, _footprint(x, y, facing, building))
                 for facing, run in _frontage_runs(free, avenue_cells) for x, y in run)
        spot = next(((facing, rect) for facing, rect in spots if free.issuperset(rect.cells())
                     and all(_distance(rect, other.rect) >= spacing for other in placed)), None)
        if spot:
            placed.append(CityPlacement(building, *spot))
            free.difference_update(spot[1].cells())
    return placed


_FRONT_FIRST = {"N": lambda c: (c[1], c[0]), "S": lambda c: (-c[1], c[0]), "E": lambda c: (-c[0], c[1]), "W": lambda c: c}


def _place_houses(free, road_cells, lots, houses, rng, top_fit_choices):
    """Fill the lots' remaining frontage, each spot with one of the first ``top_fit_choices`` that fit. Takes their
    cells out of ``free``."""
    placed = []
    for lot in lots:
        for facing in DIRS:
            for x, y in sorted(_frontage(lot & free, facing, road_cells), key=_FRONT_FIRST[facing]):
                if (x, y) not in free:   # taken since
                    continue
                fitting = ((building, rect) for building in houses
                           if free.issuperset((rect := _footprint(x, y, facing, building)).cells()))
                options = list(islice(fitting, top_fit_choices))
                if options:
                    building, rect = rng.choice(options)
                    placed.append(CityPlacement(building, facing, rect))
                    free.difference_update(rect.cells())
    return placed


def plan_city(seed, net, catalog, algo):
    """The building placements for one seeded road network: the single entry point for the city on show and the one
    that's built, so they're the same."""
    lots = _find_lots(net.road_cells, net.fine)
    free = set().union(*lots)
    buildings = _load_buildings(catalog, algo.banned_buildings)
    landmarks = _place_landmarks(
        free, net.big_fine_cells, [b for b in buildings if b.type == 2], algo.landmark_spacing,
    )
    return landmarks + _place_houses(
        free, net.road_cells, lots, [b for b in buildings if b.type == 1], _seeded_rng(seed, _PLACEMENT_STREAM),
        algo.type1_top_fit_choices,
    )
