"""Export a city ``.schem`` into a copied MC world save.

The inverse of :mod:`citygen.tools.world_reader`. It slices the city voxel
grid into 16x16x16 sections, bit-packs each section's ``block_states`` the same
way the reader unpacks them, assembles chunk NBT + region files, and writes them
into a byte-for-byte copy of the source world. Only the copied world's
overworld region files, player/spawn location, save-list name, and icon are
changed, so the output keeps the source world's native save structure.

Scope is deliberately small: just place the city in the copied world. No
lighting is baked (``isLightOn`` is false so MC relights on load).
"""

from __future__ import annotations

import io
import os
import shutil
import struct
import time
import zlib
from pathlib import Path

import nbtlib
import numpy as np
from nbtlib import Byte, Compound, Double, Float, Int, List, Long, LongArray, String
from PIL import Image

from citygen.tools.blocks import is_air, parse_state
from citygen.tools.schem import read_schem
from citygen.tools.world_reader import release_name_for, resolve_region_dir, source_data_version

# Standard overworld build range; heightmap values are stored relative to the
# world floor and MC uses 9 bits per column for a 384-tall world.
_MIN_WORLD_Y = -64
_WORLD_HEIGHT = 384
_HEIGHTMAP_BITS = _WORLD_HEIGHT.bit_length()  # 9

_TARGET_GROUND_Y = 64  # world Y the city ground plane is seated at

WORLD_ICON_SIZE = 64  # icon.png edge MC shows in the save list

# What a world export reports is a share of its time, in percent: reading the schematic, composing the chunks (most of
# it, chunk by chunk), encoding the regions, then level.dat.
_COMPOSING, _ENCODING, _LEVEL, _DONE = 23, 91, 99, 100


# --- A chunk


def _pack(values, bits):
    """Bit-pack values into longs (no cross-long spill; MC 1.16+ layout).

    Inverse of ``world_reader._palette_indexes``.
    """
    per_long = 64 // bits
    out = np.zeros(-(-values.size // per_long), dtype=np.uint64)
    for slot in range(per_long):
        chunk = values[slot::per_long].astype(np.uint64)
        out[:chunk.size] |= chunk << np.uint64(slot * bits)
    return LongArray(out.view(np.int64).tolist())


def _palette_entry(state):
    name, props = parse_state(state)
    entry = Compound({"Name": String(name)})
    if props:
        entry["Properties"] = Compound({key: String(value) for key, value in props.items()})
    return entry


def _section(sy, positions, states):
    """One section of a chunk: the ``states`` at ``positions`` in it (by y, z, then x), and air everywhere else."""
    palette = {"minecraft:air": 0}
    indexes = np.zeros(4096, dtype=np.int64)
    indexes[positions] = [palette.setdefault(state, len(palette)) for state in states]
    block_states = Compound({"palette": List[Compound]([_palette_entry(state) for state in palette])})
    if len(palette) > 1:
        block_states["data"] = _pack(indexes, max(4, (len(palette) - 1).bit_length()))
    return Compound({
        "Y": Byte(sy),
        "block_states": block_states,
        "biomes": Compound({"palette": List[String]([String("minecraft:plains")])}),
    })


def _chunk_nbt(cx, cz, sections, heights, block_entities, data_version):
    heightmap = _pack(np.clip(heights, 0, _WORLD_HEIGHT), _HEIGHTMAP_BITS)
    return Compound({
        "DataVersion": Int(data_version),
        "xPos": Int(cx),
        "zPos": Int(cz),
        "yPos": Int(sections[0]["Y"]),
        "Status": String("minecraft:full"),
        "sections": List[Compound](sections),
        "block_entities": List[Compound](block_entities),
        "Heightmaps": Compound({"MOTION_BLOCKING": heightmap, "WORLD_SURFACE": heightmap}),
        "isLightOn": Byte(0),
        "InhabitedTime": Long(0),
        "LastUpdate": Long(0),
    })


def _write_region(path, chunks):
    """Write an ``.mca`` region file from ``{(cx, cz): chunk_compound}``."""
    header = bytearray(8192)   # the location and timestamp tables, a sector each
    body = bytearray()
    now = int(time.time())
    for (cx, cz), compound in chunks.items():
        nbt = io.BytesIO()
        nbtlib.File(compound).write(nbt)
        raw = zlib.compress(nbt.getvalue())
        payload = struct.pack(">IB", len(raw) + 1, 2) + raw
        payload += bytes(-len(payload) % 4096)
        slot = ((cx & 31) + (cz & 31) * 32) * 4
        struct.pack_into(">I", header, slot, (2 + len(body) // 4096) << 8 | len(payload) // 4096)
        struct.pack_into(">I", header, 4096 + slot, now)
        body += payload
    Path(path).write_bytes(header + body)


# --- The blocks


def _anchor_column(mask):
    """Return (x, z, surface_y) of the solid column nearest the city centre.

    ``mask`` is the (H, L, W) non-air mask indexed ``[y][z][x]``. The exact
    centre can be an empty gap in the generated city, so we snap to the closest
    column that actually has ground.
    """
    _, length, width = mask.shape
    zs, xs = np.nonzero(mask.any(axis=0))
    nearest = np.argmin((zs - length / 2) ** 2 + (xs - width / 2) ** 2)
    z, x = int(zs[nearest]), int(xs[nearest])
    return x, z, int(np.nonzero(mask[:, z, x])[0].max())


def _runs(*keys):
    """``(start, end)`` of each stretch of the arrays ``keys`` over which none of them changes."""
    changes = np.any([key[1:] != key[:-1] for key in keys], axis=0)
    bounds = [0, *(np.nonzero(changes)[0] + 1).tolist(), len(keys[0])]
    return list(zip(bounds, bounds[1:]))


def _block_entities_by_chunk(block_entities, origin, base_y):
    by_chunk = {}
    for be in block_entities:
        x, y, z = be.x + origin[0], be.y + base_y, be.z + origin[1]
        entry = Compound({"id": String(be.id), "x": Int(x), "y": Int(y), "z": Int(z), **be.data})
        by_chunk.setdefault((x >> 4, z >> 4), []).append(entry)
    return by_chunk


def write_blocks(grid, states, block_entities, region_dir, data_version, base_y, progress):
    """Write ``grid`` (indexes into ``states``, as :func:`citygen.tools.schem.read_schem` has them) as region files in
    ``region_dir``, its bottom layer at ``base_y``. Returns where to stand, ``(x, y, z)``.

    ``progress(completed, total)`` as it goes.
    """
    progress(_COMPOSING, _DONE)
    mask = ~np.isin(grid, [index for index, state in states.items() if is_air(state)])
    ys, zs, xs = np.nonzero(mask)
    if ys.size == 0:
        raise ValueError("schematic has no non-air blocks")

    # Anchor a guaranteed-solid column (the one nearest the city centre) at the
    # world origin. Some source worlds or game modes can ignore the stored Y
    # spawn, so make 0,0 land on the city instead of an empty column.
    anchor_x, anchor_z, anchor_top = _anchor_column(mask)
    origin = (-anchor_x, -anchor_z)
    x, y, z = xs + origin[0], ys + base_y, zs + origin[1]
    order = np.lexsort((y >> 4, z >> 4, x >> 4))   # by chunk, then by section
    x, y, z, values = x[order], y[order], z[order], grid[mask][order]
    cx, cz, sy = x >> 4, z >> 4, y >> 4
    column = (z & 15) * 16 + (x & 15)
    position = (y & 15) * 256 + column
    section_ys = range(int(sy.min()), int(sy.max()) + 1)
    entities = _block_entities_by_chunk(block_entities, origin, base_y)

    regions = {}
    reported = _COMPOSING
    chunks = _runs(cx, cz)
    for done, (start, end) in enumerate(chunks):
        percent = _COMPOSING + (_ENCODING - _COMPOSING) * done // len(chunks)
        if percent > reported:
            reported = percent
            progress(percent, _DONE)

        heights = np.zeros(256, dtype=np.int64)   # of each column's top above the world's floor; 0 for an empty one
        np.maximum.at(heights, column[start:end], y[start:end] - _MIN_WORLD_Y + 1)
        filled = {int(sy[start + a]): slice(start + a, start + b) for a, b in _runs(sy[start:end])}
        sections = [
            _section(section_y, position[blocks], [states[index] for index in values[blocks].tolist()])
            for section_y in section_ys for blocks in [filled.get(section_y, slice(0))]
        ]
        chunk = int(cx[start]), int(cz[start])
        regions.setdefault((chunk[0] >> 5, chunk[1] >> 5), {})[chunk] = _chunk_nbt(
            *chunk, sections, heights, entities.get(chunk, []), data_version,
        )

    progress(_ENCODING, _DONE)
    for (rx, rz), region in regions.items():
        _write_region(os.path.join(region_dir, f"r.{rx}.{rz}.mca"), region)
    return 0, anchor_top + base_y + 1, 0


# --- The save around them


def _copy_source_world(source_world, out_dir):
    """Replace ``out_dir`` with a byte-for-byte copy of ``source_world``, but for its overworld's region files; returns
    where those go."""
    source, output = (os.path.normcase(os.path.abspath(path)) for path in (source_world, out_dir))
    if source == output:
        raise ValueError("Output world directory must be different from the source world.")
    if Path(source).is_relative_to(output) or Path(output).is_relative_to(source):
        raise ValueError("Source and output world directories must not contain each other.")
    shutil.rmtree(out_dir, ignore_errors=True)
    shutil.copytree(source_world, out_dir)
    region_dir = os.path.join(out_dir, os.path.relpath(resolve_region_dir(source_world), source_world))
    os.makedirs(region_dir, exist_ok=True)
    for stale_region in Path(region_dir).glob("r.*.*.mca"):
        stale_region.unlink()
    return region_dir


def _edit_level_dat(out_dir, data_version, spawn, world_name):
    """Edit the copied world's ``level.dat`` in place.

    The copied save already has the source world's native structure, so only edit
    the fields needed for the exported city: keep version labels aligned, rename
    the save, and recenter the player/spawn onto the city.
    """
    path = os.path.join(out_dir, "level.dat")
    level = nbtlib.load(path)
    data = level["Data"]

    data["LevelName"] = String(world_name)
    data["SpawnX"], data["SpawnY"], data["SpawnZ"] = map(Int, spawn)
    data["DataVersion"] = Int(data_version)
    if "Version" in data:
        data["Version"]["Id"] = Int(data_version)
        data["Version"]["Name"] = String(release_name_for(data_version))

    player = data.setdefault("Player", Compound())
    player["Pos"] = List[Double]([Double(spawn[0] + 0.5), Double(spawn[1]), Double(spawn[2] + 0.5)])
    player["Motion"] = List[Double]([Double(0.0), Double(0.0), Double(0.0)])
    player["FallDistance"] = Float(0.0)
    player["OnGround"] = Byte(1)
    player["Dimension"] = String("minecraft:overworld")
    player.setdefault("Rotation", List[Float]([Float(0.0), Float(0.0)]))
    level.save(path, gzipped=True)


def schem_to_world(schem_path, out_dir, source_world, world_name, icon_path, progress):
    """Read a city ``.schem`` and write it into a copy of ``source_world`` at ``out_dir``, saved as ``world_name`` with
    the picture at ``icon_path`` in the save list.

    The source save is copied byte-for-byte, its overworld region files are purged, the generated regions
    are written back into that same layout, and ``level.dat`` is edited so the
    copied world opens at the city. ``progress(completed, total)`` as it goes.
    """
    progress(0, _DONE)
    schem = read_schem(schem_path)
    city_ground_y = -schem.offset[1] - 1   # as step2_build authors the offset
    data_version = source_data_version(source_world)   # the source world's own, so it loads natively

    if not os.path.isdir(source_world):
        raise FileNotFoundError(f"Source world not found: {source_world}")
    region_dir = _copy_source_world(source_world, out_dir)
    spawn = write_blocks(schem.grid, schem.states, schem.block_entities, region_dir, data_version,
                         _TARGET_GROUND_Y - city_ground_y, progress)
    progress(_LEVEL, _DONE)
    _edit_level_dat(out_dir, data_version, spawn, world_name)
    with Image.open(icon_path) as image:
        icon = image.convert("RGBA").resize((WORLD_ICON_SIZE, WORLD_ICON_SIZE), Image.LANCZOS)
    icon.save(os.path.join(out_dir, "icon.png"))
    progress(_DONE, _DONE)
