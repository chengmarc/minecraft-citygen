"""Sponge v3 ``.schem`` files: tiles and their rotation, reading and writing, and the voxel grids tiles are stamped
into."""

from __future__ import annotations

from collections import namedtuple
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import nbtlib
import numpy as np
from nbtlib import ByteArray, Compound, Int, IntArray, List, Short, String

from citygen.tools.blocks import format_state, is_air, parse_state


# --- Tiles, and turning them

_CLOCKWISE = {"north": "east", "east": "south", "south": "west", "west": "north"}


# A block entity travelling with a tile: local (x, y, z) within the tile's cells,
# the namespaced id ("minecraft:chest"), and ``data`` -- an nbtlib Compound of the
# rest of the block-entity NBT (contents, sign text, banner patterns, ...). The
# data is carried verbatim; only the position moves under transforms, and the
# block's own orientation lives in the cell state (rotated by ``rot_state``).
BlockEntity = namedtuple("BlockEntity", ("x", "y", "z", "id", "data"))


def translate_block_entities(block_entities, dx, dy, dz):
    """Shift every block entity by (dx, dy, dz), returning a new list."""
    return [be._replace(x=be.x + dx, y=be.y + dy, z=be.z + dz) for be in block_entities]


@dataclass(frozen=True, slots=True)
class Tile:
    cells: list[list[list[str]]]   # block states, [y][z][x]
    ground_offset: int = 0
    block_entities: tuple = ()

    @property
    def height(self):
        return len(self.cells)

    @property
    def length(self):
        return len(self.cells[0])

    @property
    def width(self):
        return len(self.cells[0][0])


def rot_state(state):
    """A block state turned a quarter clockwise."""
    name, props = parse_state(state)
    if not props:
        return state
    rotated = {}
    for key, value in props.items():
        if key == "facing":
            value = _CLOCKWISE.get(value, value)
        elif key == "axis":
            value = {"x": "z", "z": "x"}.get(value, value)
        elif key == "rotation" and value.isdigit():   # standing signs, banners, skulls: 0-15 around the compass
            value = str((int(value) + 4) % 16)
        rotated[_CLOCKWISE.get(key, key)] = value   # a fence's or a wall's side
    return format_state(name, rotated)


def rot_tile(tile, turns):
    """A tile turned ``turns`` quarters clockwise."""
    for _ in range(turns % 4):
        length = tile.length
        cells = [
            [[rot_state(layer[z][x]) for z in reversed(range(length))] for x in range(tile.width)]
            for layer in tile.cells
        ]
        # A cell at (x, z) moves to (length - 1 - z, x); block entities follow.
        block_entities = tuple(be._replace(x=length - 1 - be.z, z=be.x) for be in tile.block_entities)
        tile = Tile(cells, tile.ground_offset, block_entities)
    return tile


# --- Palette-indexed voxel grids that tiles are stamped into
# A grid is a numpy array indexed ``[y][z][x]`` whose values index a
# ``{block_state: index}`` palette with air at 0.


def new_palette():
    return {"minecraft:air": 0}


def intern_state(palette, state):
    """Palette index of ``state``, adding it on first use."""
    return palette.setdefault(state, len(palette))


def _index_cells(cells, palette):
    """``cells`` as a grid of indexes into ``palette``, which gets the states it lacks."""
    return np.array([[[intern_state(palette, state) for state in row] for row in layer] for layer in cells], np.int32)


def cells_to_grid(cells):
    """``cells`` as ``(grid, {index: state})``, with air at 0."""
    palette = new_palette()
    grid = _index_cells(cells, palette)
    return grid, {index: state for state, index in palette.items()}


def stamp_tile(grid, palette, tile, px, py, pz, footprint=None):
    """Write a tile's non-air cells into ``grid`` with its origin at (px, py, pz).

    Cells outside the grid are clipped. When a ``footprint`` (z, x) mask is
    given, every column that receives a block is marked in it. Returns the tile's
    block entities, moved along with it.
    """
    max_height, span_z, span_x = grid.shape
    for gy, layer in enumerate(tile.cells, py):
        if not 0 <= gy < max_height:
            continue
        for gz, row in enumerate(layer, pz):
            if not 0 <= gz < span_z:
                continue
            for gx, state in enumerate(row, px):
                if is_air(state) or not 0 <= gx < span_x:
                    continue
                if footprint is not None:
                    footprint[gz, gx] = True
                grid[gy, gz, gx] = intern_state(palette, state)
    return translate_block_entities(tile.block_entities, px, py, pz)


# --- Reading
# Only files written below are read, so a palette index is one or two varint bytes.


class Schem(NamedTuple):
    grid: np.ndarray           # palette indexes, [y][z][x]
    states: dict[int, str]     # the palette, by index
    offset: tuple[int, int, int]
    block_entities: list[BlockEntity]


def _decode_varints(raw):
    data = np.asarray(raw).astype(np.uint8)
    continues = (data & 0x80) != 0
    starts = np.nonzero(~np.concatenate(([False], continues[:-1])))[0]
    values = data[starts].astype(np.int32)
    two = continues[starts]
    values[two] = (values[two] & 0x7F) | (data[starts[two] + 1].astype(np.int32) << 7)
    return values


def read_schem(path):
    schem = nbtlib.load(path)["Schematic"]
    blocks = schem["Blocks"]
    shape = tuple(int(schem[side]) for side in ("Height", "Length", "Width"))
    return Schem(
        _decode_varints(blocks["Data"]).reshape(shape),
        {int(index): state for state, index in blocks["Palette"].items()},
        tuple(int(value) for value in schem["Offset"]),
        [BlockEntity(*map(int, entry["Pos"]), str(entry["Id"]), entry.get("Data", Compound()))
         for entry in blocks["BlockEntities"]],
    )


def read_tile(path):
    """A ``.schem`` as a Tile; its ground offset is recovered from the stored Y offset."""
    schem = read_schem(path)
    cells = [[[schem.states[index] for index in row] for row in layer] for layer in schem.grid.tolist()]
    return Tile(cells, max(0, -schem.offset[1]), tuple(schem.block_entities))


# --- Writing


def _encode_varints(flat):
    """Encode a numpy array of palette indexes as Sponge schematic varints."""
    assert int(flat.max(initial=0)) < 16384, "palette too big for 2-byte varint"
    out = bytearray()
    step = 10_000_000
    for i in range(0, flat.size, step):
        chunk = flat[i:i + step].astype(np.int64)
        low = chunk < 128
        lengths = np.where(low, 1, 2)
        offsets = np.zeros(chunk.size, dtype=np.int64)
        np.cumsum(lengths[:-1], out=offsets[1:])
        buf = np.zeros(int(offsets[-1] + lengths[-1]), dtype=np.uint8)
        buf[offsets] = np.where(low, chunk, (chunk & 0x7F) | 0x80)
        buf[offsets[~low] + 1] = chunk[~low] >> 7
        out += buf.tobytes()
    return np.frombuffer(bytes(out), dtype=np.int8)


def _block_entity_tag(be):
    entry = Compound({"Id": String(be.id), "Pos": IntArray([be.x, be.y, be.z])})
    if be.data:
        entry["Data"] = Compound(be.data)
    return entry


def write_schem_grid(grid, palette, path, data_version, offset=(0, 0, 0), block_entities=()):
    """Write a grid, and the ``{block state: index}`` palette it indexes, as a ``.schem``."""
    height, length, width = grid.shape
    file = nbtlib.File({"Schematic": Compound({
        "Version": Int(3),
        "DataVersion": Int(data_version),
        "Width": Short(width),
        "Height": Short(height),
        "Length": Short(length),
        "Offset": IntArray(offset),
        "Blocks": Compound({
            "Palette": Compound({state: Int(index) for state, index in palette.items()}),
            "Data": ByteArray(_encode_varints(grid.reshape(-1))),
            "BlockEntities": List[Compound]([_block_entity_tag(be) for be in block_entities]),
        }),
        "Metadata": Compound({}),
    })})
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    file.save(path, gzipped=True)


def write_schem_cells(cells, path, data_version, offset=(0, 0, 0), block_entities=()):
    palette = {}
    write_schem_grid(_index_cells(cells, palette), palette, path, data_version, offset, block_entities)
