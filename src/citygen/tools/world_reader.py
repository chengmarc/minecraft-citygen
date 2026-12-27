"""MC world saves: where a save keeps its region files, which version it is (and so what every output is stamped
with), and a minimal reader for its blocks.

The reader handles modern Anvil worlds (the section block_states palette format, MC 1.18+; the bundled default_world
is 26.1.2). It uses only the region container and the section block_states palette/data, so it does not depend on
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

from citygen.tools.blocks import AIR_BLOCKS


# --- Where a save keeps its region files


def _normalized(path: os.PathLike[str] | str | None) -> str:
    if not path:
        return ""
    return os.path.normpath(str(Path(path).expanduser()))


def _region_dir_candidates(save_path: os.PathLike[str] | str | None) -> list[str]:
    save_root = _normalized(save_path)
    if not save_root:
        return []
    base = Path(save_root)
    if base.name.lower() == "region":
        return [str(base)]
    return [
        os.path.normpath(str(base / "region")),
        os.path.normpath(str(base / "dimensions" / "minecraft" / "overworld" / "region")),
    ]


def _contains_region_files(region_dir: str) -> bool:
    return bool(region_dir) and os.path.isdir(region_dir) and any(Path(region_dir).glob("r.*.*.mca"))


def has_region_files(save_path: os.PathLike[str] | str | None) -> bool:
    """Return True when save_path contains at least one .mca region file."""
    return _contains_region_files(resolve_region_dir(save_path))


def resolve_region_dir(save_path: os.PathLike[str] | str | None) -> str:
    candidates = _region_dir_candidates(save_path)
    for candidate in candidates:
        if _contains_region_files(candidate):
            return candidate
    for candidate in candidates:
        if os.path.isdir(candidate):
            return candidate
    return candidates[0] if candidates else ""


def _missing_region_dir_message(save_path, checked_paths):
    checked_lines = "\n".join(f"- {path}" for path in checked_paths) or "- <save>/region"
    return (
        "MC world region directory not found.\n"
        f"Configured save: {save_path or '<not set>'}\n"
        "Checked:\n"
        f"{checked_lines}\n"
        "Choose your world folder on the Extract tab."
    )


# --- The save's version

# Forward-only compatibility floor. Older schematics can be upgraded forward into
# newer MC versions, but backward is impossible, so every stamp is clamped
# up to this floor.
HARD_FLOOR_DATA_VERSION = 4790  # MC 26.1.2

# DataVersion -> MC release name, used only to label the detected source
# world in the GUI. Hand-maintained (display only): add newer releases as they
# ship; an unknown DataVersion just falls back to its raw number, so a missing
# entry is purely cosmetic.
RELEASE_NAMES = {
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
    if not save_path:
        return None
    level_dat = os.path.join(save_path, "level.dat")
    if not os.path.isfile(level_dat):
        return None
    try:
        data = nbtlib.load(level_dat).get("Data")
        if data is None:
            return None
        version = data.get("DataVersion")
        return int(version) if version is not None else None
    except Exception:  # boundary: a damaged file fails in as many ways as there are to read it
        return None


def source_data_version(save_path: str | None) -> int:
    """DataVersion every output is stamped with: the source world's own, clamped up to the floor.

    Stamping any newer version would skip rename/upgrade steps for blocks that
    changed after the source version (forward-only compatibility).
    """
    detected = detect_world_data_version(save_path)
    resolved = detected if detected is not None else HARD_FLOOR_DATA_VERSION
    return max(resolved, HARD_FLOOR_DATA_VERSION)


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


class World:
    def __init__(self, save_path):
        self.save_path = save_path
        self.region_dir = resolve_region_dir(save_path)
        self._chunks = {}          # (cx,cz) -> chunk nbt (or None)
        self._sections = {}        # (cx,cz,sy) -> (palette, decoded index array or None)
        self._regions = {}         # (rx,rz) -> region file bytes (or None if absent)
        if not os.path.isdir(self.region_dir):
            raise FileNotFoundError(_missing_region_dir_message(save_path, _region_dir_candidates(save_path)))

    def _region_bytes(self, rx, rz):
        """Return the whole .mca file bytes for a region (cached), or None."""
        key = (rx, rz)
        if key in self._regions:
            return self._regions[key]
        data = read_region(self.region_dir, rx, rz)
        self._regions[key] = data
        return data

    @staticmethod
    def _decode_palette_indexes(data, palette_size):
        longs = np.asarray(data, dtype=np.int64).view(np.uint64)
        bits = max(4, (palette_size - 1).bit_length())
        per_long = 64 // bits
        mask = np.uint64((1 << bits) - 1)
        i = np.arange(4096, dtype=np.intp)
        shifts = (i % per_long * bits).astype(np.uint64)
        return (longs[i // per_long] >> shifts & mask).tolist()

    @staticmethod
    def _block_properties(entry):
        props = entry.get("Properties")
        return {str(key): str(props[key]) for key in props} if props else None

    def load_chunk(self, cx, cz):
        """Return the parsed chunk NBT at chunk coords (cx, cz), or None if absent."""
        if (cx, cz) in self._chunks:
            return self._chunks[(cx, cz)]
        data = self._region_bytes(cx >> 5, cz >> 5)
        nbt = chunk_nbt(data, cx, cz, self.region_dir) if data is not None else None
        chunk = nbtlib.File.parse(io.BytesIO(nbt)) if nbt is not None else None
        self._chunks[(cx, cz)] = chunk
        return chunk

    def _section(self, cx, cz, sy):
        key = (cx, cz, sy)
        if key in self._sections:
            return self._sections[key]
        chunk = self.load_chunk(cx, cz)
        result = (None, None)
        if chunk is not None:
            for s in chunk.get("sections", []):
                if int(s["Y"]) == sy:
                    bs = s.get("block_states")
                    if bs is None:
                        break
                    palette = list(bs["palette"])
                    data = bs.get("data")
                    if data is None:
                        result = (palette, None)      # uniform section
                    else:
                        result = (palette, self._decode_palette_indexes(data, len(palette)))
                    break
        self._sections[key] = result
        return result

    def block(self, x, y, z):
        """Return (name, properties_dict_or_None) or ('minecraft:air', None)."""
        cx, cz, sy = x >> 4, z >> 4, y >> 4
        palette, idx = self._section(cx, cz, sy)
        if palette is None:
            return ("minecraft:air", None)
        v = 0 if idx is None else idx[(y & 15) * 256 + (z & 15) * 16 + (x & 15)]
        entry = palette[v]
        return str(entry["Name"]), self._block_properties(entry)

    def block_positions_in_section(self, cx, cz, sy, block_names):
        """Return world positions for target block names in one chunk section.

        This checks the raw section palette before decoding packed block-state
        indexes, so callers can skip whole sections that cannot contain the
        requested blocks.
        """
        targets = frozenset(str(name) for name in block_names)
        if not targets:
            return []
        chunk = self.load_chunk(cx, cz)
        if chunk is None:
            return []

        block_states = None
        for section in chunk.get("sections", []):
            if int(section["Y"]) == sy:
                block_states = section.get("block_states")
                break
        if block_states is None:
            return []

        raw_palette = list(block_states["palette"])
        names = [str(entry["Name"]) for entry in raw_palette]
        target_indexes = {
            index: name
            for index, name in enumerate(names)
            if name in targets
        }
        if not target_indexes:
            return []

        data = block_states.get("data")
        if data is None:
            name = target_indexes.get(0)
            if name is None:
                return []
            return [
                ((cx << 4) + lx, (sy << 4) + ly, (cz << 4) + lz, name)
                for ly in range(16)
                for lz in range(16)
                for lx in range(16)
            ]

        _palette, indexes = self._section(cx, cz, sy)
        if indexes is None:
            return []
        positions = []
        for offset, palette_index in enumerate(indexes):
            name = target_indexes.get(palette_index)
            if name is None:
                continue
            ly = offset >> 8
            remainder = offset & 255
            lz = remainder >> 4
            lx = remainder & 15
            positions.append(((cx << 4) + lx, (sy << 4) + ly, (cz << 4) + lz, name))
        return positions

    def is_chunk_empty(self, cx, cz):
        """Return True when the chunk is absent from the region file."""
        return self.load_chunk(cx, cz) is None
