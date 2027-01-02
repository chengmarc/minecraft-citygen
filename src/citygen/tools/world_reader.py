"""MC world saves: where a save keeps its region files, which version it is (and so what every output is stamped
with), and a minimal reader for its blocks.

The reader handles modern Anvil worlds (the section block_states palette format, MC 1.18+; the bundled default_world
is 26.1). It uses only the region container and the section block_states palette/data, so it does not depend on
anvil-parser's (outdated) block decoder.
"""

from __future__ import annotations

import gzip
import io
import os
import struct
import zlib
from pathlib import Path

import nbtlib
import numpy as np


# --- Where a save keeps its region files


def _region_dir_candidates(save_path):
    save = os.path.normpath(save_path)
    if os.path.basename(save).lower() == "region":
        return [save]
    return [os.path.join(save, "region"), os.path.join(save, "dimensions", "minecraft", "overworld", "region")]


def _contains_region_files(region_dir):
    return any(Path(region_dir).glob("r.*.*.mca"))


def has_region_files(save_path):
    """Whether a save, or a folder of region files, has any."""
    return bool(save_path) and _contains_region_files(resolve_region_dir(save_path))


def resolve_region_dir(save_path):
    """Where a save keeps its overworld's region files: the first place that has some, else that's there at all."""
    candidates = _region_dir_candidates(save_path)
    return next(filter(_contains_region_files, candidates), None) or next(filter(os.path.isdir, candidates), candidates[0])


# --- The save's version

# Forward-only compatibility floor. Older schematics can be upgraded forward into
# newer MC versions, but backward is impossible, so every stamp is clamped
# up to this floor.
HARD_FLOOR_DATA_VERSION = 4786  # MC 26.1

# DataVersion -> MC release name, used only to label the detected source
# world in the GUI. Hand-maintained (display only): add newer releases as they
# ship; an unknown DataVersion just falls back to its raw number, so a missing
# entry is purely cosmetic.
RELEASE_NAMES = {
    4786: "26.1",
    4788: "26.1.1",
    4790: "26.1.2",
    4903: "26.2",
    5023: "26.3",
    5136: "26.4",
    5141: "26.4.1",
}


def release_name_for(data_version: int) -> str:
    """Human release label for a DataVersion, for display only."""
    return RELEASE_NAMES.get(data_version) or f"DataVersion {data_version}"


def detect_world_data_version(save_path: str) -> int | None:
    """Read ``Data.DataVersion`` from a world's ``level.dat``, or None."""
    try:
        return int(nbtlib.load(os.path.join(save_path, "level.dat"))["Data"]["DataVersion"])
    except Exception:  # boundary: a damaged file fails in as many ways as there are to read it
        return None


def source_data_version(save_path: str) -> int:
    """DataVersion every output is stamped with: the source world's own, clamped up to the floor.

    Stamping any newer version would skip rename/upgrade steps for blocks that
    changed after the source version (forward-only compatibility).
    """
    return max(detect_world_data_version(save_path) or 0, HARD_FLOOR_DATA_VERSION)


# --- Its blocks

_DECOMPRESSORS = {1: gzip.decompress, 2: zlib.decompress, 3: bytes}


def read_region(region_dir, rx, rz):
    """The whole .mca file of a region as bytes, or None if there isn't one."""
    try:
        with open(f"{region_dir}/r.{rx}.{rz}.mca", "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def chunk_nbt(region, cx, cz, region_dir):
    """The uncompressed NBT of the chunk at chunk coords (cx, cz), from its region file's bytes, or None if absent. One
    too big for the region file has a file of its own beside it in ``region_dir``."""
    if len(region) < 4096:
        return None
    offset = struct.unpack_from(">I", region, ((cx & 31) + (cz & 31) * 32) * 4)[0] >> 8
    if not offset:
        return None
    pos = offset * 4096
    length, compression = struct.unpack_from(">IB", region, pos)
    decompress = _DECOMPRESSORS.get(compression & 0x7F)
    if decompress is None:
        raise ValueError(f"Unsupported Anvil compression type: {compression}")
    if compression & 0x80:
        return decompress(Path(region_dir, f"c.{cx}.{cz}.mcc").read_bytes())
    return decompress(region[pos + 5:pos + 4 + length])


def _palette_indexes(data, palette_size):
    longs = np.asarray(data, dtype=np.int64).view(np.uint64)
    bits = max(4, (palette_size - 1).bit_length())
    per_long = 64 // bits
    mask = np.uint64((1 << bits) - 1)
    i = np.arange(4096, dtype=np.intp)
    shifts = (i % per_long * bits).astype(np.uint64)
    return (longs[i // per_long] >> shifts & mask).tolist()


class World:
    """A save's blocks, each file and chunk read once, when it's first needed."""

    def __init__(self, save_path):
        self.region_dir = resolve_region_dir(save_path)
        if not os.path.isdir(self.region_dir):
            checked = "\n".join(f"- {path}" for path in _region_dir_candidates(save_path))
            raise FileNotFoundError(
                f"MC world region directory not found.\nConfigured save: {save_path}\nChecked:\n{checked}\n"
                "Choose your world folder on the Extract tab."
            )
        self._regions = {}    # (rx, rz) -> region file bytes, or None if absent
        self._chunks = {}     # (cx, cz) -> chunk nbt, or None if absent
        self._palettes = {}   # (cx, cz, sy) -> (the section's palette, its packed indexes or None), or None if absent
        self._indexes = {}    # (cx, cz, sy) -> the section's indexes

    def load_chunk(self, cx, cz):
        """Return the parsed chunk NBT at chunk coords (cx, cz), or None if absent."""
        if (cx, cz) not in self._chunks:
            region = cx >> 5, cz >> 5
            if region not in self._regions:
                self._regions[region] = read_region(self.region_dir, *region)
            data = self._regions[region]
            nbt = chunk_nbt(data, cx, cz, self.region_dir) if data is not None else None
            self._chunks[cx, cz] = nbtlib.File.parse(io.BytesIO(nbt)) if nbt is not None else None
        return self._chunks[cx, cz]

    def _section_palette(self, cx, cz, sy):
        key = cx, cz, sy
        if key not in self._palettes:
            sections = (self.load_chunk(cx, cz) or {}).get("sections", [])
            states = next((section.get("block_states") for section in sections if int(section["Y"]) == sy), None)
            self._palettes[key] = (states["palette"], states.get("data")) if states else None
        return self._palettes[key]

    def _section_indexes(self, cx, cz, sy):
        """The palette index of each of the section's blocks, by y, z, then x. Decoding them is slow, so it's only done
        for a section whose blocks are wanted."""
        key = cx, cz, sy
        if key not in self._indexes:
            palette, data = self._section_palette(cx, cz, sy)
            self._indexes[key] = [0] * 4096 if data is None else _palette_indexes(data, len(palette))
        return self._indexes[key]

    def block(self, x, y, z):
        """A block's ``(name, properties)``, the properties None if it has none; air where there's no chunk."""
        section = x >> 4, z >> 4, y >> 4
        found = self._section_palette(*section)
        if found is None:
            return "minecraft:air", None
        entry = found[0][self._section_indexes(*section)[(y & 15) * 256 + (z & 15) * 16 + (x & 15)]]
        props = entry.get("Properties")
        return str(entry["Name"]), {str(key): str(value) for key, value in props.items()} if props else None

    def block_positions_in_section(self, cx, cz, sy, names):
        """``(x, y, z, name)`` of every block in one chunk section whose name is one of ``names``."""
        found = self._section_palette(cx, cz, sy)
        wanted = {index: str(entry["Name"]) for index, entry in enumerate(found[0]) if entry["Name"] in names} if found else {}
        if not wanted:
            return []
        return [
            ((cx << 4) + (at & 15), (sy << 4) + (at >> 8), (cz << 4) + (at >> 4 & 15), wanted[index])
            for at, index in enumerate(self._section_indexes(cx, cz, sy)) if index in wanted
        ]
