"""The building catalog (``catalog.json``) and its pieces' ``.schem`` files.

Extraction writes the catalog and one ``.schem`` per piece; everything after it reads them back through this module. An
entry is either one ``whole`` piece (``<key>.schem``) or a stack of ``bottom``/``middle``/``top`` pieces
(``<key>_<part>.schem``) whose middle can repeat.
"""

from __future__ import annotations

import json
import os

from citygen.tools.schem import read_tile, Tile, translate_block_entities

WHOLE = "whole"
STACK_PARTS = ("bottom", "middle", "top")
_DEFAULT_STACK = [1, 1]

_piece = {}  # path -> ((mtime_ns, size), Tile)


def read_catalog(catalog_path):
    with open(catalog_path, encoding="utf-8") as fh:
        return json.load(fh)


def write_catalog(catalog, catalog_path):
    with open(catalog_path, "w", encoding="utf-8") as fh:
        json.dump(catalog, fh, indent=2)


def new_entry(build_type, size, ground_offset, pieces, stack=None):
    """An entry; ``stack``, the ``[min, max]`` middle count, is kept for a stacked building only (default ``[1, 1]``)."""
    entry = {"type": build_type, "size": size, "ground_offset": ground_offset, "pieces": pieces}
    if WHOLE not in pieces:
        entry["stack"] = stack or _DEFAULT_STACK
    return entry


def middle_count(entry, rng):
    """How many middle sections a placed copy of the building gets: drawn from its ``stack``, or 0 when whole."""
    return rng.randint(*entry["stack"]) if "stack" in entry else 0


def part_names(entry, n_mid):
    """The pieces a building is put together from, from the bottom up, with ``n_mid`` middle sections when stacked."""
    if WHOLE in entry["pieces"]:
        return [WHOLE]
    bottom, middle, top = STACK_PARTS
    return [bottom, *[middle] * n_mid, top]


def piece_path(builds_dir, key, part):
    name = key if part == WHOLE else f"{key}_{part}"
    return os.path.join(builds_dir, name + ".schem")


def piece(builds_dir, key, part):
    """One piece's Tile, cached by path while the file is unchanged.

    The app is one long-lived process, and every extraction rewrites the same
    ``<key>.schem`` names, so a cache keyed by path alone hands back the previous
    extraction's buildings.
    """
    path = piece_path(builds_dir, key, part)
    stat = os.stat(path)
    stamp = (stat.st_mtime_ns, stat.st_size)
    cached = _piece.get(path)
    if cached is None or cached[0] != stamp:
        cached = _piece[path] = (stamp, read_tile(path))
    return cached[1]


def assemble(builds_dir, key, n_mid, catalog):
    """One building as a Tile, with ``n_mid`` middle sections when stacked."""
    cells, block_entities = [], []
    for part in part_names(catalog[key], n_mid):
        tile = piece(builds_dir, key, part)
        block_entities += translate_block_entities(tile.block_entities, 0, len(cells), 0)
        cells += tile.cells
    return Tile(cells, block_entities=tuple(block_entities))
