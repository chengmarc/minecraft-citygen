"""The city as pictures of its pieces and where each goes, for the Build tab to put up on screen while the build runs.

Everything is drawn once on its own, at the scale and angle of the city's render (:func:`step3_build.render`), so the
pieces in place are that render, near enough to swap one for the other. Nothing here is part of the city itself: the
build works the same without it.

A picture's place is in pixels, from the back corner of the city's ground: a block along x is 2 right and 1 down, a
block along z 2 left and 1 down, a block up 3 up.
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np
from PIL import Image

from citygen.core.assemble import _road_placements, _schem_offsets
from citygen.core.city_layout import filler_rng, seat, stack_height_rng
from citygen.settings import CELL
from citygen.tools import blocks
from citygen.tools.catalog import middle_count, piece, STACK_PARTS, WHOLE
from citygen.tools.render_isometric import cells_to_grid, ISO_MARGIN, render_grid_visible_iso

SHEET_WIDTH = 2400

_RIM = "citygen:rim"   # a stand-in block around a building's buried rows, erased from its picture
_RIM_SHADES = (255, 214, 183)   # its colour's red and blue on the renderer's three faces
blocks.COLORS[_RIM] = (255, 0, 255)


# --- The pieces' pictures


def _turned(grid, turns):
    """A (y, z, x) grid turned clockwise, as :func:`citygen.tools.schem.rot_tile` turns a tile."""
    return np.rot90(grid, -turns, axes=(1, 2))


def _picture(grid, states, buried=0):
    """``grid`` as (image, dx, dy) from its back corner at its foot, or None if it's all air.

    The lowest ``buried`` rows are under the ground, so what would show of their two near sides is left out.
    """
    if not grid.any():
        return None
    height, length, width = grid.shape
    if buried:
        rim = max(states) + 1
        states = {**states, rim: _RIM}
        rimmed = np.zeros((height, length + 1, width + 1), np.int32)
        rimmed[:, :length, :width] = grid
        rimmed[:buried, length, :] = rim
        rimmed[:buried, :, width] = rim
        grid, length = rimmed, length + 1
    image = render_grid_visible_iso(grid, states)
    if buried:
        pixels = np.array(image)
        red, green, blue = (pixels[..., channel] for channel in range(3))
        pixels[(green == 0) & (red == blue) & np.isin(red, _RIM_SHADES)] = 0
        image = Image.fromarray(pixels)
    box = image.getchannel("A").getbbox()
    return image.crop(box), box[0] - (ISO_MARGIN + length * 2), box[1] - (ISO_MARGIN + height * 3)


def piece_pictures(roads, catalog, builds_dir):
    """Every extracted piece's picture in each of its four turns, ``{key: (image, dx, dy)}``:

    ``r<prefix>/<turn>/<x><z>`` a road tile, a cell at a time, so a crossing can cover part of an avenue;
    ``f<index>/<turn>`` a fill prop; ``g`` a cell of the ground fill; ``b<number><w, b, m or t>/<turn>`` a building's
    whole, bottom, middle or top.
    """
    pictures = {}

    def add(key, grid, states, buried=0):
        made = _picture(grid, states, buried)
        if made:
            pictures[key] = made

    offsets = _schem_offsets(roads.tiles)
    for prefix, tile in roads.tiles.items():
        *_size, states, grid = cells_to_grid(tile.cells)
        for turn in range(4):
            turned = _turned(grid, (turn - offsets[prefix]) % 4)
            for z in range(turned.shape[1] // CELL):
                for x in range(turned.shape[2] // CELL):
                    add(f"r{prefix}/{turn}/{x}{z}",
                        turned[:, z * CELL:(z + 1) * CELL, x * CELL:(x + 1) * CELL], states)
    for index, prop in enumerate(roads.fill_props):
        *_size, states, grid = cells_to_grid(prop.cells)
        for turn in range(4):
            add(f"f{index}/{turn}", _turned(grid, turn), states)
    *_size, states, grid = cells_to_grid(roads.ground_fill.cells)   # a small pattern, repeated over the cell
    add("g", np.tile(grid, (1, -(-CELL // grid.shape[1]), -(-CELL // grid.shape[2])))[:, :CELL, :CELL], states)
    for number, entry in catalog.items():
        for part in entry["pieces"]:
            buried = min(entry["ground_offset"] + 1, entry["pieces"][part]) if part in (WHOLE, STACK_PARTS[0]) else 0
            *_size, states, grid = cells_to_grid(piece(builds_dir, number, part).cells)
            for turn in range(4):
                add(f"b{number}{part[0]}/{turn}", _turned(grid, turn), states, buried)
    return pictures


def pack(pictures):
    """The pictures on one sheet, each once, and ``{key: [x, y, width, height, dx, dy]}``."""
    index_of, images, which = {}, [], {}
    for key, (image, dx, dy) in pictures.items():
        index = index_of.setdefault((image.size, image.tobytes()), len(images))
        if index == len(images):
            images.append(image)
        which[key] = index, dx, dy
    corners = {}
    x = y = row = 0
    for index in sorted(range(len(images)), key=lambda i: -images[i].height):
        width, height = images[index].size
        if x + width + 1 > SHEET_WIDTH:
            x, y, row = 0, y + row + 1, 0
        corners[index] = x, y
        x, row = x + width + 1, max(row, height)
    sheet = Image.new("RGBA", (SHEET_WIDTH, y + row))
    for index, corner in corners.items():
        sheet.paste(images[index], corner)
    return sheet, {key: [*corners[index], *images[index].size, dx, dy] for key, (index, dx, dy) in which.items()}


# --- Where each goes


class _Item(NamedTuple):
    x: int      # the cells it stands on
    y: int
    w: int
    h: int
    land: list   # [key, block x, block z, block y] of each picture that is ground, drawn first
    parts: list  # and of each that stands on it, from the bottom up


def _items(seed, network, placements, catalog, roads):
    """Everything in the city, a road cell, a building or an empty lot cell at a time. Heights are from the ground
    plane. The buildings' heights and the fill props are drawn as :func:`citygen.core.assemble.assemble_city` draws
    them, from the same streams."""
    fine, items, taken = network["size"].fine, [], set()
    ground = -roads.ground_fill.ground_offset

    def lawn(cells):
        return [["g", x * CELL, y * CELL, ground] for x, y in cells]

    heights = stack_height_rng(seed)
    for placement in placements:
        number, rect = placement.building.num, placement.rect
        entry = catalog[number]
        turn, (bx, bz) = seat(placement, *entry["size"])
        middles, tall = middle_count(entry, heights), entry["pieces"]
        names = [WHOLE] if WHOLE in tall else [STACK_PARTS[0], *[STACK_PARTS[1]] * middles, STACK_PARTS[2]]
        parts, y = [], -entry["ground_offset"]
        for name in names:
            parts.append([f"b{number}{name[0]}/{turn}", bx, bz, y])
            y += tall[name]
        width, depth = entry["size"][::-1] if turn % 2 else entry["size"]
        taken.update((x, z) for z in range(bz // CELL, -(-(bz + depth) // CELL))
                     for x in range(bx // CELL, -(-(bx + width) // CELL)))
        items.append(_Item(rect.x0, rect.y0, rect.cols, rect.rows, lawn(rect.cells()), parts))

    cells = {}   # each tile over the ones before it, as they're stamped
    deck, offsets = -next(iter(roads.tiles.values())).ground_offset, _schem_offsets(roads.tiles)
    for prefix, turn, bx, bz in _road_placements(network):
        tile = roads.tiles[prefix]
        across, down = tile.width // CELL, tile.length // CELL
        if (turn - offsets[prefix]) % 2:
            across, down = down, across
        for j in range(down):
            for i in range(across):
                x, y = bx // CELL + i, bz // CELL + j
                cells[x, y] = _Item(x, y, 1, 1, [[f"r{prefix}/{turn}/{i}{j}", x * CELL, y * CELL, deck]], [])
    items += cells.values()

    props = filler_rng(seed)
    for y in range(fine):
        for x in range(fine):
            if (x, y) in network["road_cells"] or (x, y) in taken:
                continue
            parts = []
            if roads.fill_props:
                index, turn = props.choice(range(len(roads.fill_props))), props.randint(0, 3)
                parts = [[f"f{index}/{turn}", x * CELL, y * CELL, -roads.fill_props[index].ground_offset]]
            items.append(_Item(x, y, 1, 1, lawn([(x, y)]), parts))
    return items


def _back_to_front(items, fine):
    """The order to draw them in: each after everything on the cells behind it."""
    owner = {}
    for item in items:
        for y in range(item.y, item.y + item.h):
            for x in range(item.x, item.x + item.w):
                owner[x, y] = item
    done, out = set(), []
    for corner in sorted(owner, key=lambda cell: (sum(cell), cell)):
        stack = [owner[corner]]
        while stack:
            item = stack[-1]
            if id(item) in done:
                stack.pop()
                continue
            behind = [owner.get((item.x - 1, y)) for y in range(item.y, item.y + item.h)]
            behind += [owner.get((x, item.y - 1)) for x in range(item.x, item.x + item.w)]
            waiting = [other for other in behind if other is not None and id(other) not in done]
            if waiting:
                stack += waiting
                continue
            done.add(id(item))
            out.append(stack.pop())
    return out


def _share_behind(across):
    """How much of a square city is behind the diagonal ``across`` of the way (0 to 1) from its far corner to its near
    one: the diagonal is widest halfway, so going by it alone would put up most of the city in the middle of the build.
    """
    return 2 * across ** 2 if across < 0.5 else 1 - 2 * (1 - across) ** 2


def plan_scene(seed, network, placements, catalog, roads, places):
    """What the page puts up, from ``places`` (:func:`pack`):

    ``pictures``: ``[x, y, width, height]`` on the sheet, each once; ``width`` and ``height`` of the whole city's
    picture, as its render is trimmed; ``land``, the ``[x, y, width, height]`` of its ground in that, without what stands
    on it; ``items``, to draw in order: ``[when, land, parts]``, ``when`` being how much
    of the city stands before the item does (0 to 1, from the far corner to the near one), and the other two flat lists
    of ``picture, x, y``.
    """
    fine = network["size"].fine
    items = _back_to_front(_items(seed, network, placements, catalog, roads), fine)
    index_of, pictures, placed = {}, [], []

    def put(parts):
        out = []
        for key, bx, bz, y in parts:
            if key not in places:   # all air
                continue
            sx, sy, width, height, dx, dy = places[key]
            index = index_of.setdefault((sx, sy), len(pictures))
            if index == len(pictures):
                pictures.append([sx, sy, width, height])
            out.append((index, (bx - bz) * 2 + dx, bx + bz - y * 3 + dy))
        return out

    for item in items:
        across = (item.x + item.w / 2 + item.y + item.h / 2) / (2 * fine)
        placed.append((_share_behind(across), put(item.land), put(item.parts)))
    boxes = [(x, y, x + pictures[i][2], y + pictures[i][3]) for _when, land, parts in placed for i, x, y in land + parts]
    left, top = min(box[0] for box in boxes) - ISO_MARGIN, min(box[1] for box in boxes) - ISO_MARGIN
    right, bottom = max(box[2] for box in boxes) + ISO_MARGIN, max(box[3] for box in boxes) + ISO_MARGIN

    def flat(parts):
        return [value for index, x, y in parts for value in (index, x - left, y - top)]

    span = fine * CELL   # the ground is a diamond, twice as wide as it's high, down to the picture's foot
    land = [-2 * span - left, -top, 4 * span, bottom - ISO_MARGIN]
    return {"width": right - left, "height": bottom - top, "land": land, "pictures": pictures,
            "items": [[round(when, 4), flat(land), flat(parts)] for when, land, parts in placed]}
