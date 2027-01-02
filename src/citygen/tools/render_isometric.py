"""Isometric rasterizer for schematic cells and voxel grids."""

from __future__ import annotations

from typing import NamedTuple

import numpy as np
from PIL import Image
from numba import njit

from citygen.tools.blocks import block_color, is_air
from citygen.tools.schem import cells_to_grid, read_schem


class IsoScale(NamedTuple):
    """A block's size in pixels: its top's width and height, and its sides' height."""
    tile_w: int
    tile_h: int
    block_h: int


PIECE_SCALE = IsoScale(12, 6, 8)
_CITY_SCALE = IsoScale(4, 2, 3)

ISO_MARGIN = 16


@njit(cache=True)
def _draw_triangle(img, depth, p0x, p0y, p0d, p1x, p1y, p1d, p2x, p2y, p2d, r, g, b):
    h, w, _ = img.shape
    min_x = max(0, int(np.floor(min(p0x, p1x, p2x))))
    max_x = min(w - 1, int(np.ceil(max(p0x, p1x, p2x))))
    min_y = max(0, int(np.floor(min(p0y, p1y, p2y))))
    max_y = min(h - 1, int(np.ceil(max(p0y, p1y, p2y))))
    den = (p1y - p2y) * (p0x - p2x) + (p2x - p1x) * (p0y - p2y)
    if den == 0.0:
        return
    for py_i in range(min_y, max_y + 1):
        py = py_i + 0.5
        for px_i in range(min_x, max_x + 1):
            px = px_i + 0.5
            a = ((p1y - p2y) * (px - p2x) + (p2x - p1x) * (py - p2y)) / den
            b0 = ((p2y - p0y) * (px - p2x) + (p0x - p2x) * (py - p2y)) / den
            c = 1.0 - a - b0
            if a >= -0.0001 and b0 >= -0.0001 and c >= -0.0001:
                d = a * p0d + b0 * p1d + c * p2d
                if d > depth[py_i, px_i]:
                    depth[py_i, px_i] = d
                    img[py_i, px_i, 0] = r
                    img[py_i, px_i, 1] = g
                    img[py_i, px_i, 2] = b
                    img[py_i, px_i, 3] = 255


@njit(cache=True)
def _project(corner, scale, ox, oy):
    """Where a block's corner is in the picture, and how near it is."""
    x, y, z = corner
    tile_w, tile_h, block_h = scale
    return (x - z) * (tile_w // 2) + ox, (x + z) * (tile_h // 2) - y * block_h + oy, x + y + z


@njit(cache=True)
def _draw_face(img, depth, corners, color, shade, scale, ox, oy):
    """One face of a block, from its four (x, y, z) corners in turn; nearer faces cover farther ones."""
    ax, ay, ad = _project(corners[0], scale, ox, oy)
    bx, by, bd = _project(corners[1], scale, ox, oy)
    cx, cy, cd = _project(corners[2], scale, ox, oy)
    dx, dy, dd = _project(corners[3], scale, ox, oy)
    r, g, b = min(255, int(color[0] * shade)), min(255, int(color[1] * shade)), min(255, int(color[2] * shade))
    _draw_triangle(img, depth, ax, ay, ad, bx, by, bd, cx, cy, cd, r, g, b)
    _draw_triangle(img, depth, ax, ay, ad, cx, cy, cd, dx, dy, dd, r, g, b)


@njit(cache=True)
def _raster_visible_iso(grid, solid, colors, img, depth, scale, ox, oy):
    """Draw each solid block's top, south and east faces, where no solid block is against them."""
    H, L, W = grid.shape
    for y in range(H):
        for z in range(L):
            for x in range(W):
                if not solid[grid[y, z, x]]:
                    continue
                color = colors[grid[y, z, x]]
                x1, y1, z1 = x + 1, y + 1, z + 1
                if y1 == H or not solid[grid[y1, z, x]]:
                    top = ((x, y1, z), (x1, y1, z), (x1, y1, z1), (x, y1, z1))
                    _draw_face(img, depth, top, color, 1.06, scale, ox, oy)
                if z1 == L or not solid[grid[y, z1, x]]:
                    south = ((x, y1, z1), (x1, y1, z1), (x1, y, z1), (x, y, z1))
                    _draw_face(img, depth, south, color, 0.72, scale, ox, oy)
                if x1 == W or not solid[grid[y, z, x1]]:
                    east = ((x1, y1, z), (x1, y1, z1), (x1, y, z1), (x1, y, z))
                    _draw_face(img, depth, east, color, 0.84, scale, ox, oy)


def render_grid_visible_iso(grid, states, scale=_CITY_SCALE):
    """A voxel grid of indexes into ``states`` (``{index: block state}``) as a picture, transparent around it."""
    H, L, W = grid.shape
    solid = np.zeros(max(states) + 1, dtype=np.bool_)
    colors = np.zeros((len(solid), 3), dtype=np.uint8)
    for index, state in states.items():
        solid[index] = not is_air(state)
        colors[index] = block_color(state)
    half_w, half_h = scale.tile_w // 2, scale.tile_h // 2
    width = (W + L) * half_w + ISO_MARGIN * 2
    height = (W + L) * half_h + H * scale.block_h + scale.tile_h + ISO_MARGIN * 2
    img = np.zeros((height, width, 4), dtype=np.uint8)
    depth = np.full((height, width), -1.0e20, dtype=np.float32)
    _raster_visible_iso(grid.astype(np.int32, copy=False), solid, colors, img, depth, tuple(scale),
                        ISO_MARGIN + L * half_w, ISO_MARGIN + H * scale.block_h)
    return Image.fromarray(img, "RGBA")


def render_schem_visible_iso(path, scale=_CITY_SCALE):
    schem = read_schem(path)
    return render_grid_visible_iso(schem.grid, schem.states, scale)


def render_cells_visible_iso(cells, scale=_CITY_SCALE):
    return render_grid_visible_iso(*cells_to_grid(cells), scale)


def warm_up():
    """Compile the numba rasterizer now instead of on the first real render.

    The first call in a process imports numba and JIT-compiles (or loads the
    on-disk cache for) ``_raster_visible_iso``, which takes seconds. The warm-up
    renders a one-block grid through the same entry point as real renders, so
    it compiles the same specialization.
    """
    render_cells_visible_iso([[["minecraft:stone"]]])


def trim_to_content(image):
    """``image`` cut to what's drawn on it, with ``ISO_MARGIN`` transparent pixels all round.

    The canvas is sized for the schematic's full height, so a city that doesn't
    reach the top of it leaves empty rows above.
    """
    box = image.getchannel("A").getbbox()
    if box is None:
        return image
    left, top, right, bottom = box
    return image.crop((
        max(0, left - ISO_MARGIN), max(0, top - ISO_MARGIN),
        min(image.width, right + ISO_MARGIN), min(image.height, bottom + ISO_MARGIN),
    ))
