"""The city as one voxel grid: the road grid (:func:`build_road_grid`), then seated buildings and lot fill
(:func:`assemble_city`)."""

from __future__ import annotations

from typing import NamedTuple

import numpy as np

from citygen.core.city_layout import filler_rng, seat, stack_height_rng
from citygen.core.road_network import iter_placements, iter_tile_catalogue, RoadNetwork, rot_ports
from citygen.settings import CELL
from citygen.tools.blocks import is_air
from citygen.tools.catalog import assemble, middle_count
from citygen.tools.schem import intern_state, new_palette, rot_tile, stamp_tile, translate_block_entities

# --- The road grid


def _tile_port_dirs(tile):
    """Directions (N=z0, S=zmax, W=x0, E=xmax) where road surface reaches the edge."""
    width, length = tile.width, tile.length

    def road(x, z):
        return any("gray_concrete" in layer[z][x] for layer in tile.cells)

    xs = range(int(width * 0.25), int(width * 0.75) + 1)
    zs = range(int(length * 0.25), int(length * 0.75) + 1)
    edges = {
        "N": [(x, 0) for x in xs], "S": [(x, length - 1) for x in xs],
        "W": [(0, z) for z in zs], "E": [(width - 1, z) for z in zs],
    }
    return {direction for direction, edge in edges.items() if any(road(x, z) for x, z in edge)}


def schem_offsets(tiles):
    """How far each built .schem road tile is rotated from its vector base."""
    vector_base = {name[:2]: base for _layer, base, name in iter_tile_catalogue()}
    offsets = {}
    for prefix, tile in tiles.items():
        detected = _tile_port_dirs(tile)
        base = vector_base[prefix]
        offsets[prefix] = next(
            (k for k in range(4) if {direction for direction, _ in rot_ports(base, k)} == detected),
            0,
        )
    return offsets


class RoadGrid(NamedTuple):
    """Every road tile of ``network`` stamped into one voxel grid, before it's seated on the city's ground."""
    network: RoadNetwork
    grid: np.ndarray
    palette: dict[str, int]
    ground_offset: int
    block_entities: list


def build_road_grid(net, tiles):
    """Stamp every road tile of ``net`` into one voxel grid, from the network ``tiles`` of
    :func:`citygen.core.road_pieces.load_road_pieces`."""
    ground_offsets = {tile.ground_offset for tile in tiles.values()}
    if len(ground_offsets) > 1:
        raise ValueError(f"road assets disagree on ground offsets: {sorted(ground_offsets)}")
    offsets = schem_offsets(tiles)
    span = net.fine * CELL
    grid = np.zeros((max(tile.height for tile in tiles.values()), span, span), dtype=np.int16)
    palette = new_palette()
    turned = {}
    block_entities = []
    for prefix, rotation, fx, fy in iter_placements(net):
        key = prefix, (rotation - offsets[prefix]) % 4
        if key not in turned:
            turned[key] = rot_tile(tiles[prefix], key[1])
        tile, bx, bz = turned[key], fx * CELL, fy * CELL
        grid[:, bz:bz + tile.length, bx:bx + tile.width] = 0
        stamp_tile(grid, palette, tile, bx, 0, bz)
        block_entities += translate_block_entities(tile.block_entities, bx, 0, bz)
    return RoadGrid(net, grid, palette, ground_offsets.pop(), block_entities)


# --- Seating the buildings, and filling the lots
# Everything is positioned against one ground plane (``ground_y``): an asset's
# bottom row sits at ``ground_y - ground_offset``, where ``ground_offset`` is the
# authored emerald-marker height inside the asset. The grid is shifted by
# ``_PLAYER_ANCHOR_MARGIN`` on x/z to leave room for the origin anchor column.

_PLAYER_ANCHOR_MARGIN = 1
_CITY_ANCHOR_BLOCK = "minecraft:smooth_stone"  # solid block for the origin anchor column


def assemble_city(seed, roads, placements, catalog, road_pieces, builds_dir, stage):
    """The city as one voxel grid: ``roads`` (from :func:`build_road_grid`), each of ``placements`` assembled from the
    pieces in ``builds_dir``, and every empty lot cell filled from ``road_pieces``' fill props and ground fill, all
    seated on one ground plane.

    ``stage(n)`` as each of its three stages starts: the buildings (a fraction more after each one, as they take the
    longest), the grid, the lot fill. Returns ``(grid, palette, ground, block_entities)``, ``ground`` being the height
    in the grid of the layer on top of the ground plane.
    """
    # High enough to seat the building that reaches deepest below ground.
    ground_y = max([1, *(catalog[placement.building.num]["ground_offset"] for placement in placements)])

    stage(0)
    instances = _assemble_instances(seed, placements, catalog, ground_y, builds_dir, stage)

    stage(1)
    fill_tiles = [*road_pieces.fill_props, road_pieces.ground_fill]
    height = max([
        ground_y - roads.ground_offset + len(roads.grid),
        *(y0 + tile.height for tile, _x0, y0, _z0 in instances),
        *(ground_y - tile.ground_offset + tile.height for tile in fill_tiles),
    ])
    grid, palette, build_mask, block_entities = _compose_grid(roads, ground_y - roads.ground_offset, height, instances)

    stage(2)
    net = roads.network
    empty_cells = [(fx, fy) for fy in range(net.fine) for fx in range(net.fine) if (fx, fy) not in net.road_cells]
    if road_pieces.fill_props:
        empty_cells, prop_entities = _place_fillers(
            grid, palette, build_mask, empty_cells, ground_y, road_pieces.fill_props, filler_rng(seed),
        )
        block_entities += prop_entities
    _place_ground_fill(grid, palette, build_mask, empty_cells, ground_y, road_pieces.ground_fill)

    ground = ground_y + 1
    grid[:ground + 1, 0, 0] = intern_state(palette, _CITY_ANCHOR_BLOCK)   # so pastes line up
    return grid, palette, ground, _finalize_block_entities(block_entities, grid.shape)


def _assemble_instances(seed, placements, catalog, ground_y, builds_dir, stage):
    """Each placed building turned to its road, as ``(tile, x, y, z)`` in the grid. ``stage(done)`` as it goes,
    ``done`` being the share of their blocks, 0 to 1."""
    def blocks_of(building):
        return building.width * building.depth * sum(catalog[building.num]["pieces"].values())

    height_rng = stack_height_rng(seed)
    instances = []
    blocks = reported = 0
    total = sum(blocks_of(placement.building) for placement in placements)
    for placement in placements:
        building = placement.building
        entry = catalog[building.num]
        tile = assemble(builds_dir, building.num, middle_count(entry, height_rng), catalog)
        quarter_turns, (px, pz) = seat(placement, tile.width, tile.length)
        instances.append((rot_tile(tile, quarter_turns), px + _PLAYER_ANCHOR_MARGIN, ground_y - entry["ground_offset"],
                          pz + _PLAYER_ANCHOR_MARGIN))
        blocks += blocks_of(building)
        if blocks - reported >= total / 100:
            reported = blocks
            stage(min(blocks / total, 0.999))   # short of 1, which is the next stage
    return instances


def _compose_grid(roads, road_y0, height, instances):
    """Blit the road grid and every building instance into one master voxel grid.

    Returns the grid, its palette, the footprint mask, and every block entity
    repositioned into master-grid coordinates (roads shifted by the road seat and
    anchor margin; each building by its placement origin).
    """
    margin = _PLAYER_ANCHOR_MARGIN
    road_height, span, _span = roads.grid.shape
    palette = dict(roads.palette)
    grid = np.zeros((height, margin + span, margin + span), dtype=np.int16)
    grid[road_y0:road_y0 + road_height, margin:, margin:] = roads.grid
    block_entities = translate_block_entities(roads.block_entities, margin, road_y0, margin)
    build_mask = np.zeros(grid.shape[1:], dtype=bool)
    for tile, x0, y0, z0 in instances:
        stamp_tile(grid, palette, tile, x0, y0, z0, build_mask)
        block_entities += translate_block_entities(tile.block_entities, x0, y0, z0)
    return grid, palette, build_mask, block_entities


def _place_fillers(grid, palette, build_mask, cells, ground_y, fillers, rng):
    """Drop a random, randomly-rotated fill prop (tree) into each of ``cells`` no building touches.

    Each prop is a self-contained 9x9 asset carrying its own ground, seated on the
    ground plane like any other marker asset. Returns the cells left without one,
    and the block entities the props contribute, in master-grid coordinates.
    """
    left, block_entities = [], []
    for fx, fy in cells:
        x0, z0 = _PLAYER_ANCHOR_MARGIN + fx * CELL, _PLAYER_ANCHOR_MARGIN + fy * CELL
        if build_mask[z0:z0 + CELL, x0:x0 + CELL].any():
            left.append((fx, fy))
            continue
        tile = rot_tile(rng.choice(fillers), rng.randint(0, 3))
        y0 = ground_y - tile.ground_offset
        stamp_tile(grid, palette, tile, x0, y0, z0)
        block_entities += translate_block_entities(tile.block_entities, x0, y0, z0)
    return left, block_entities


def _place_ground_fill(grid, palette, build_mask, cells, ground_y, tile):
    """Lay the ground-fill asset, 18, under each of ``cells``, around whatever building is on it.

    It's repeated across the cell a column at a time, and a column is only stamped
    where all of its non-air blocks go into empty space.
    """
    if tile.block_entities:
        raise ValueError("ground-fill asset 18 must not contain block entities")
    y0 = ground_y - tile.ground_offset
    columns = {
        (x, z): [(y0 + y, layer[z][x]) for y, layer in enumerate(tile.cells) if not is_air(layer[z][x])]
        for z in range(tile.length) for x in range(tile.width)
    }
    for fx, fy in cells:
        x0, z0 = _PLAYER_ANCHOR_MARGIN + fx * CELL, _PLAYER_ANCHOR_MARGIN + fy * CELL
        for z in range(CELL):
            for x in range(CELL):
                gx, gz = x0 + x, z0 + z
                column = columns[x % tile.width, z % tile.length]
                if build_mask[gz, gx] or any(gy < 0 or grid[gy, gz, gx] for gy, _state in column):
                    continue
                for gy, state in column:
                    grid[gy, gz, gx] = intern_state(palette, state)


def _finalize_block_entities(block_entities, grid_shape):
    """Drop out-of-bounds entities and collapse duplicates on a cell (last wins).

    A schematic must not carry a block entity outside its bounds or two on the
    same position. Blits already clip blocks to the grid; this applies the same
    clipping and one-per-cell rule to the entities.
    """
    height, span_z, span_x = grid_shape
    by_pos = {
        (be.x, be.y, be.z): be for be in block_entities
        if 0 <= be.y < height and 0 <= be.z < span_z and 0 <= be.x < span_x
    }
    return list(by_pos.values())
