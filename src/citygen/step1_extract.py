"""Step 1, the Extract tab's run: the marked road pieces and buildings, exported as ``.schem`` with their
contact sheets.
"""

from __future__ import annotations

import glob
import os
from functools import partial
from pathlib import Path

from citygen.core.markers import detect_marker_assets, extract_cuboid, parse_stack, sign_text_above
from citygen.errors import RunFailure
from citygen.paths import (
    BUILD_CATALOG, BUILDS_RENDERS, BUILDS_SCHEM, CONTACT_SHEETS, ROADS_RENDERS, ROADS_SCHEM,
)
from citygen.settings import BUILD_MARKER_Y_RANGE
from citygen.tools.contact_sheet import render_contact_sheet
from citygen.tools.render_isometric import PIECE_SCALE, render_cells_visible_iso, render_schem_visible_iso
from citygen.tools.catalog import assemble, new_entry, piece_path, STACK_PARTS, WHOLE, write_catalog
from citygen.tools.schem import write_schem_cells
from citygen.tools.world_reader import source_data_version, World

# The type of the buildings in each area. The areas name the steps extracting them, and (with an s) their contact sheet.
_BUILD_TYPES = {"house": 1, "landmark": 2}


def run(save, areas, progress):
    """Extract the road pieces and the buildings in the ``save`` world's ``areas`` (``{"road", "house", "landmark"}``,
    each a :class:`citygen.settings.Area`), and render each set with its contact sheet.

    Every output is stamped with the source world's version (see ``source_data_version``). One kind of piece is done
    after another: ``progress(step, completed, total[, detail])`` reports ``scan_roads``, ``road_pieces``,
    ``road_sheet``, then the same for the houses (``scan_houses``, ``house_pieces``, ``house_sheet``) and the landmarks,
    and a sheet step names each piece once its PNG is saved.
    """
    data_version = source_data_version(save)
    extract_roads(World(save), areas["road"], data_version, progress)
    render_contact_sheet(
        sorted(glob.glob(os.path.join(ROADS_SCHEM, "*.schem"))),
        lambda path: (Path(path).stem, render_schem_visible_iso(path, PIECE_SCALE)),
        ROADS_RENDERS, CONTACT_SHEETS["roads"], partial(progress, "road_sheet"),
    )
    clear_schems(BUILDS_SCHEM)
    world, catalog = World(save), {}
    for kind in _BUILD_TYPES:
        render_contact_sheet(
            extract_builds(world, areas[kind], kind, catalog, data_version, progress),
            lambda key: (key, render_cells_visible_iso(assemble(BUILDS_SCHEM, key, 1, catalog).cells, PIECE_SCALE)),
            BUILDS_RENDERS, CONTACT_SHEETS[f"{kind}s"], partial(progress, f"{kind}_sheet"),
        )
    write_catalog(catalog, BUILD_CATALOG)


def clear_schems(directory):
    """Make ``directory`` and delete the last run's ``.schem`` files from it."""
    os.makedirs(directory, exist_ok=True)
    for path in Path(directory).glob("*.schem"):
        path.unlink()


def _find_assets(world, area, kind, progress):
    """The marked assets in ``area``, reported as the step ``scan_<kind>s``."""
    report = partial(progress, f"scan_{kind}s")
    report(0, len(area.chunks()))
    return detect_marker_assets(world, area, BUILD_MARKER_Y_RANGE, report)


def extract_roads(world, area, data_version, progress):
    """Each marked road piece and fill prop, as ``<the name on its sign>.schem``."""
    clear_schems(ROADS_SCHEM)
    assets = _find_assets(world, area, "road", progress)
    extracted = 0
    for index, asset in enumerate(assets):
        progress("road_pieces", index, len(assets))   # before its (slow) extraction
        name = sign_text_above(world, asset.emerald).replace(" ", "")
        if name and len(asset.cuboids) == 1:   # a road piece has one layer, and a sign naming it
            cells, block_entities = extract_cuboid(world, asset.cuboids[0])
            write_schem_cells(
                cells, os.path.join(ROADS_SCHEM, name + ".schem"), data_version,
                offset=(0, -asset.ground_offset, 0), block_entities=block_entities,
            )
            extracted += 1
        progress("road_pieces", index + 1, len(assets))
    if not extracted:
        raise RunFailure(
            "no_road_pieces",
            "Road extraction found no assets in the configured region. "
            "Check the road bounds or the bundled default world content.",
        )


def extract_builds(world, area, kind, catalog, data_version, progress):
    """Each marked building in ``area`` as its pieces' ``.schem`` files, added to ``catalog`` under the next numbers,
    which it returns. ``kind`` is one of ``_BUILD_TYPES``."""
    assets = _find_assets(world, area, kind, progress)
    keys = [f"{len(catalog) + number:03d}" for number in range(1, len(assets) + 1)]
    for index, (key, asset) in enumerate(zip(keys, assets)):
        progress(f"{kind}_pieces", index, len(assets))   # before its (slow) extraction
        pieces = {}
        for part, cuboid in zip((WHOLE,) if len(asset.cuboids) == 1 else STACK_PARTS, asset.cuboids):
            cells, block_entities = extract_cuboid(world, cuboid)
            write_schem_cells(cells, piece_path(BUILDS_SCHEM, key, part), data_version, block_entities=block_entities)
            pieces[part] = len(cells)
        stack = parse_stack(sign_text_above(world, asset.emerald))
        catalog[key] = new_entry(_BUILD_TYPES[kind], asset.size, asset.ground_offset, pieces, stack)
        progress(f"{kind}_pieces", index + 1, len(assets))
    return keys
