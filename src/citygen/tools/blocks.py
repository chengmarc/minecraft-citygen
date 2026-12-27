"""MC block states: ``name[prop=val,...]`` parsing and formatting, air, and each block's render colour."""

from __future__ import annotations

import csv
from pathlib import Path

AIR_BLOCKS = frozenset({"minecraft:air", "minecraft:cave_air", "minecraft:void_air"})


def parse_state(state):
    """Split ``name[prop=val,...]`` into (name, properties_dict_or_None)."""
    if "[" not in state:
        return state, None
    name, rest = state.split("[", 1)
    props = {}
    for pair in rest.rstrip("]").split(","):
        key, _, value = pair.partition("=")
        props[key] = value
    return name, props


def format_state(name, props):
    """Inverse of :func:`parse_state`, with properties in sorted key order."""
    if not props:
        return name
    return name + "[" + ",".join(f"{key}={props[key]}" for key in sorted(props)) + "]"


def _block_id(state):
    """Return a namespaced block id from a block state or base name."""
    name = state.split("[", 1)[0]
    return name if ":" in name else f"minecraft:{name}"


def is_air(state):
    return state in AIR_BLOCKS or _block_id(state) in AIR_BLOCKS


# --- Render colours

COLOR_RENDER_CSV = Path(__file__).resolve().parents[1] / "data" / "color_render.csv"
UNKNOWN_BLOCK_RGBA = (255, 0, 255)


def load_render_colors():
    """Each block's render colour: its vivid_* columns, or the sampled r/g/b where a row has none."""
    colors = {}
    with open(COLOR_RENDER_CSV, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            prefix = "vivid_" if row["vivid_r"] else ""
            colors[row["block_name"]] = tuple(int(row[prefix + channel]) for channel in "rgb")
    return colors


COLORS = load_render_colors()


def block_color(state):
    return COLORS.get(_block_id(state), UNKNOWN_BLOCK_RGBA)
