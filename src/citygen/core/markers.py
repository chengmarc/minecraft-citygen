"""Finding assets in a world by their marker blocks, and copying them out.

Road pieces, fill props and buildings all use direct gold/diamond marker pairs:
one pair exports a whole asset, and three vertically aligned pairs export
bottom/middle/top pieces. The emerald next to the bottom gold marks ground level,
and the sign above that emerald carries the asset metadata.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from nbtlib import Compound

from citygen.tools.blocks import format_state
from citygen.tools.schem import BlockEntity


_MARKER_BLOCKS = {"minecraft:gold_block", "minecraft:diamond_block", "minecraft:emerald_block"}
# Chunk block-entity keys that describe position/identity rather than payload.
_BE_META_KEYS = ("id", "x", "y", "z", "keepPacked")


@dataclass(frozen=True)
class MarkerAssetComponent:
    size: list          # [width, depth] in blocks
    cuboids: list       # one cuboid or bottom/middle/top cuboids
    ground_offset: int  # emerald marker Y relative to the lowest cuboid bottom
    emerald: tuple      # emerald marker paired with the bottom gold


def _cuboid_from_pair(gold, diamond):
    x0, x1 = sorted((gold[0], diamond[0]))
    y0, y1 = sorted((gold[1], diamond[1]))
    z0, z1 = sorted((gold[2], diamond[2]))
    return x0, x1, y0, y1, z0, z1


def marker_blocks_in_region(world, areas, y_range, on_progress):
    """Every gold, diamond and emerald block in any of the ``areas`` between ``y_range``'s heights, by block name;
    ``on_progress(done, total)`` as each of its chunks is searched."""
    y_lo, y_hi = y_range
    found = {name: [] for name in _MARKER_BLOCKS}
    chunks = list(dict.fromkeys(chunk for area in areas for chunk in area.chunks()))   # each once, where areas overlap
    for done, (cx, cz) in enumerate(chunks, start=1):
        for sy in range(y_lo >> 4, (y_hi >> 4) + 1):
            for x, y, z, name in world.block_positions_in_section(cx, cz, sy, _MARKER_BLOCKS):
                if y_lo <= y <= y_hi and any(area.x0 <= x <= area.x1 and area.z0 <= z <= area.z1 for area in areas):
                    found[name].append((x, y, z))
        on_progress(done, len(chunks))
    return found


def _diamond_faces_gold(diamond, gold):
    """A valid build diamond is north/west/up from its gold origin marker."""
    return diamond[0] <= gold[0] and diamond[1] >= gold[1] and diamond[2] <= gold[2]


def _nearby_horizontal_emerald(gold, emeralds):
    candidates = [
        emerald for emerald in emeralds
        if max(abs(emerald[0] - gold[0]), abs(emerald[2] - gold[2])) == 1
    ]
    return min(candidates, key=lambda pos: (pos[2], pos[0], pos[1])) if candidates else None


def pair_gold_diamond_markers(golds, diamonds):
    """Pair each gold marker with its closest unused north/west/up diamond; a gold without one is left out."""
    unused = set(diamonds)
    cuboids = []
    for gold in sorted(golds, key=lambda pos: (pos[2], pos[0], pos[1])):
        candidates = [diamond for diamond in unused if _diamond_faces_gold(diamond, gold)]
        if not candidates:
            continue
        diamond = min(
            candidates,
            key=lambda pos: (
                (gold[0] - pos[0]) ** 2 + (gold[1] - pos[1]) ** 2 + (gold[2] - pos[2]) ** 2,
                pos[2],
                pos[0],
                pos[1],
            ),
        )
        unused.remove(diamond)
        cuboids.append((_cuboid_from_pair(gold, diamond), gold))
    return cuboids


def group_marker_cuboids(cuboids, emeralds):
    """Group cuboids by vertical alignment into one- or three-layer assets.

    A group of any other size, or without an emerald beside its bottom gold, is left out.
    """
    grouped = {}
    for cuboid, gold in cuboids:
        x0, x1, _y0, _y1, z0, z1 = cuboid
        grouped.setdefault((x0, x1, z0, z1), []).append((cuboid, gold))

    components = []
    for (x0, x1, z0, z1), group in sorted(grouped.items(), key=lambda item: (item[0][2], item[0][0])):
        group.sort(key=lambda item: (item[0][2], item[0][3], item[0][4], item[0][0]))
        if len(group) not in (1, 3):
            continue
        bottom_cuboid, bottom_gold = group[0]
        emerald = _nearby_horizontal_emerald(bottom_gold, emeralds)
        if emerald is None:
            continue
        components.append(MarkerAssetComponent(
            size=[x1 - x0 + 1, z1 - z0 + 1],
            cuboids=[cuboid for cuboid, _gold in group],
            ground_offset=emerald[1] - bottom_cuboid[2],
            emerald=emerald,
        ))
    return components


def detect_marker_assets(world, areas, y_range, on_progress):
    """Detect marker-authored assets from the gold/diamond marker pairs in the ``areas``, taken as one.

    Each gold is paired with the closest unused diamond. The resulting cuboids are
    grouped by identical X/Z footprint, so three vertically aligned cuboids become
    a bottom/middle/top asset and a single cuboid becomes a whole asset.
    """
    found = marker_blocks_in_region(world, areas, y_range, on_progress)
    pairs = pair_gold_diamond_markers(found["minecraft:gold_block"], found["minecraft:diamond_block"])
    return group_marker_cuboids(pairs, found["minecraft:emerald_block"])


def _block_entities_in(world, x0, x1, z0, z1):
    """Yield ``(x, y, z, nbt)`` for every block entity in the columns ``x0..x1``, ``z0..z1``."""
    for cx in range(x0 >> 4, (x1 >> 4) + 1):
        for cz in range(z0 >> 4, (z1 >> 4) + 1):
            for be in (world.load_chunk(cx, cz) or {}).get("block_entities", []):
                x, y, z = int(be["x"]), int(be["y"]), int(be["z"])
                if x0 <= x <= x1 and z0 <= z <= z1:
                    yield x, y, z, be


def _sign_line(raw):
    """Display text of one sign line, across the JSON, component, and plain forms."""
    text = str(raw)
    try:
        parsed = json.loads(text)
    except (ValueError, TypeError):
        return text
    if isinstance(parsed, dict):
        return str(parsed.get("text", ""))
    if isinstance(parsed, str):
        return parsed
    return text


def sign_text_above(world, marker):
    """Text of the sign one block above ``marker`` (an asset's metadata sign), or ""."""
    x, y, z = marker
    for _x, sign_y, _z, be in _block_entities_in(world, x, x, z, z):
        if sign_y == y + 1 and "sign" in str(be.get("id", "")):
            lines = [_sign_line(message) for side in ("front_text", "back_text")
                     for message in be.get(side, {}).get("messages", [])]
            return " ".join(line for line in lines if line)
    return ""


def parse_stack(text):
    """``[min, max]`` from a sign's ``stack: n`` or ``stack: min-max``, or None if it says neither."""
    match = re.search(r"stack\s*:\s*(\d+)(?:\s*-\s*(\d+))?", text, re.I)
    return sorted((int(match[1]), int(match[2] or match[1]))) if match else None


def _cuboid_block_entities(world, cuboid):
    """BlockEntity records inside the cuboid, positioned relative to its origin.

    Signs, chests, banners, etc. carry their NBT (text, contents, patterns)
    verbatim; only their coordinates are made local. The gold/diamond/emerald
    markers live outside the extracted cuboid, so nothing here needs filtering.
    """
    x0, x1, y0, y1, z0, z1 = cuboid
    result = []
    for x, y, z, be in _block_entities_in(world, x0, x1, z0, z1):
        be_id = str(be.get("id", ""))
        if not be_id or not y0 <= y <= y1:
            continue
        if ":" not in be_id:
            be_id = f"minecraft:{be_id}"
        data = Compound({key: value for key, value in be.items() if key not in _BE_META_KEYS})
        result.append(BlockEntity(x - x0, y - y0, z - z0, be_id, data))
    return result


def extract_cuboid(world, cuboid):
    """Read a cuboid into (cells, block_entities), blanking marker blocks to air.

    Marker blocks (gold/diamond/emerald) are blanked to air; signs and other
    block-entity blocks are kept, and their NBT is carried out as BlockEntity
    records (the authoring markers live outside the cuboid, so in-cuboid signs are
    real content).

    Grown leaves (``persistent=false``) are rewritten to
    ``persistent=true`` so they do not decay after a paste: non-persistent leaves
    whose logs fall out of range vanish over ticks, degrading the build (cherry
    canopies are the usual casualty).
    """
    x0, x1, y0, y1, z0, z1 = cuboid

    def state(x, y, z):
        name, props = world.block(x, y, z)
        if name in _MARKER_BLOCKS:
            return "minecraft:air"
        if name.endswith("leaves") and props and props.get("persistent") == "false":
            props = {**props, "persistent": "true"}
        return format_state(name, props)

    cells = [[[state(x, y, z) for x in range(x0, x1 + 1)] for z in range(z0, z1 + 1)] for y in range(y0, y1 + 1)]
    return cells, _cuboid_block_entities(world, cuboid)
