"""Step 1, the Extract tab's run: the marked road pieces and buildings, exported as ``.schem`` with their
contact sheets.
"""

from __future__ import annotations

import glob
import math
import os
from pathlib import Path

from citygen.core.markers import detect_marker_assets, extract_cuboid, parse_range, sign_text_above
from citygen.errors import RunFailure
from citygen.paths import (
    BUILD_CATALOG, BUILDS_RENDERS, BUILDS_SCHEM, CONTACT_SHEETS, ROADS_RENDERS, ROADS_SCHEM,
)
from citygen.settings import BUILD_MARKER_Y_RANGE
from citygen.tools.contact_sheet import render_contact_sheet
from citygen.tools.render_isometric import render_cells_visible_iso
from citygen.tools.catalog import assemble, new_entry, piece_path, STACK_PARTS, WHOLE, write_catalog
from citygen.tools.schem import decode_schem_cells, write_sponge_schem_cells
from citygen.tools.world_reader import source_data_version, World

# What a building of each type is called: in the steps extracting it, and (with an s) its contact sheet.
BUILD_KINDS = {1: "house", 2: "landmark"}


def run(save, road_box, build_types, progress):
    """Extract the road pieces in ``road_box`` and the buildings in ``build_types``' regions of the ``save`` world, and
    render each set with its contact sheet.

    Every output is stamped with the source world's version (see ``source_data_version``). One kind of piece is done
    after another: ``progress(step, completed, total, detail)`` reports ``scan_roads``, ``road_pieces``, ``road_sheet``,
    then the same for the houses (``scan_houses``, ``house_pieces``, ``house_sheet``) and the landmarks, and a sheet step
    names each piece once its PNG is saved.
    """
    data_version = source_data_version(save)
    extract_roads(World(save), road_box, data_version, progress)
    render_contact_sheet(
        sorted(glob.glob(os.path.join(ROADS_SCHEM, "*.schem"))),
        lambda path: (Path(path).stem, render_cells_visible_iso(decode_schem_cells(path))),
        ROADS_RENDERS, CONTACT_SHEETS["roads"],
        lambda completed, total, detail: progress("road_sheet", completed, total, detail),
    )
    clear_schems(BUILDS_SCHEM)
    world, catalog = World(save), {}
    for region in build_types:
        kind = BUILD_KINDS[region.build_type]
        keys = extract_builds(world, region, kind, catalog, data_version, progress)
        render_contact_sheet(
            keys,
            lambda key: (key, render_cells_visible_iso(assemble(BUILDS_SCHEM, key, 1, catalog).cells)),
            BUILDS_RENDERS, CONTACT_SHEETS[f"{kind}s"],
            lambda completed, total, detail, kind=kind: progress(f"{kind}_sheet", completed, total, detail),
        )
    write_catalog(catalog, BUILD_CATALOG)


def clear_schems(directory):
    """Make ``directory`` and delete the last run's ``.schem`` files from it."""
    os.makedirs(directory, exist_ok=True)
    for filename in os.listdir(directory):
        if filename.endswith(".schem"):
            os.remove(os.path.join(directory, filename))


def extract_roads(world, road_box, data_version, progress):
    """Each marked road piece and fill prop, as ``<the name on its sign>.schem``."""
    clear_schems(ROADS_SCHEM)
    progress("scan_roads", 0, math.prod(road_box.chunk_span()))
    components = detect_marker_assets(
        world, road_box.x0, road_box.x1, road_box.z0, road_box.z1, BUILD_MARKER_Y_RANGE,
        on_progress=lambda done, total: progress("scan_roads", done, total),
    )
    extracted = 0
    total = len(components)
    for index, comp in enumerate(components, start=1):
        progress("road_pieces", index - 1, total)   # before its (slow) extraction
        name = sign_text_above(world, comp.emerald).replace(" ", "").strip()
        if name and len(comp.cuboids) == 1:   # a road piece has one layer, and a sign naming it
            cells, block_entities = extract_cuboid(world, comp.cuboids[0])
            write_sponge_schem_cells(
                cells, os.path.join(ROADS_SCHEM, name + ".schem"), data_version,
                offset=(0, -comp.ground_offset, 0), block_entities=block_entities,
            )
            extracted += 1
        progress("road_pieces", index, total)
    if not extracted:
        raise RunFailure(
            "no_road_pieces",
            "Road extraction found no assets in the configured region. "
            "Check the road bounds or the bundled default world content.",
        )


def extract_builds(world, region, kind, catalog, data_version, progress):
    """Each marked building in ``region`` as its pieces' ``.schem`` files, added to ``catalog`` under the next numbers,
    which it returns. ``kind`` names the steps it reports."""
    bounds = region.bounds
    progress(f"scan_{kind}s", 0, math.prod(bounds.chunk_span()))
    components = detect_marker_assets(
        world, bounds.x0, bounds.x1, bounds.z0, bounds.z1, BUILD_MARKER_Y_RANGE,
        on_progress=lambda done, total: progress(f"scan_{kind}s", done, total),
    )
    keys = [f"{len(catalog) + number:03d}" for number in range(1, len(components) + 1)]
    for index, (key, comp) in enumerate(zip(keys, components)):
        progress(f"{kind}_pieces", index, len(components))   # before its (slow) extraction
        stack = None
        if len(comp.cuboids) == 1:
            parts = (WHOLE,)
        else:
            parts = STACK_PARTS
            stack = parse_range(sign_text_above(world, comp.emerald), (r"stack\s*:\s*",))
        pieces = {}
        for part, cuboid in zip(parts, comp.cuboids):
            cells, block_entities = extract_cuboid(world, cuboid)
            write_sponge_schem_cells(cells, piece_path(BUILDS_SCHEM, key, part), data_version, block_entities=block_entities)
            pieces[part] = cuboid[3] - cuboid[2] + 1
        catalog[key] = new_entry(region.build_type, comp.size, comp.origin, comp.ground_offset, pieces, stack)
        progress(f"{kind}_pieces", index + 1, len(components))
    return keys
