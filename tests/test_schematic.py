"""Schematic transforms, block-entity handling, the Sponge v3 container, building assembly, and city ground fill."""
import random

import nbtlib
import numpy as np
from nbtlib import Byte, Compound, String

from citygen.core import assemble, road_pieces
from citygen.settings import CELL
from citygen.tools import catalog
from citygen.tools.schem import (
    BlockEntity, read_schem, read_tile, rot_state, rot_tile, Tile, write_schem_cells, write_schem_grid,
)

V2612 = 4790
LATEST = 4903


# --- transforms -----------------------------------------------------------

def test_rot_state_rotates_directional_properties():
    state = "minecraft:oak_stairs[east=none,facing=north,half=bottom,north=low,shape=straight,south=tall,waterlogged=false]"
    assert rot_state(state) == (
        "minecraft:oak_stairs[east=low,facing=east,half=bottom,shape=straight,south=none,waterlogged=false,west=tall]"
    )


def test_rot_state_rotates_standing_sign_rotation():
    # rotation is 0-15 around the compass; a 90 deg CW turn adds 4 (mod 16).
    assert rot_state("minecraft:oak_sign[rotation=0]") == "minecraft:oak_sign[rotation=4]"
    assert rot_state("minecraft:oak_sign[rotation=14]") == "minecraft:oak_sign[rotation=2]"


def test_rot_tile_rotates_dimensions_cells_and_preserves_ground_offset():
    tile = Tile(
        [[
            ["a", "b"],
            ["c", "d"],
            ["minecraft:oak_log[axis=x]", "minecraft:oak_stairs[facing=north]"],
        ]],
        ground_offset=3,
    )

    rotated = rot_tile(tile, 1)

    assert (rotated.width, rotated.height, rotated.length) == (3, 1, 2)
    assert rotated.cells[0][0][0] == "minecraft:oak_log[axis=z]"
    assert rotated.cells[0][0][1] == "c"
    assert rotated.cells[0][0][2] == "a"
    assert rotated.cells[0][1][0] == "minecraft:oak_stairs[facing=east]"
    assert rotated.ground_offset == 3


def test_rot_tile_moves_block_entity_with_its_cell():
    # 3 wide x 2 long tile; a BE sits at (x=0, z=0). One CW turn sends a cell at
    # (x, z) to (length - 1 - z, x) -> (1, 0) for length=2.
    cells = [[["a", "b", "c"], ["d", "e", "f"]]]  # height 1, length 2, width 3
    tile = Tile(cells, block_entities=(BlockEntity(0, 0, 0, "minecraft:x", Compound()),))
    rotated = rot_tile(tile, 1)
    assert (rotated.width, rotated.length) == (2, 3)
    assert len(rotated.block_entities) == 1
    be = rotated.block_entities[0]
    assert (be.x, be.y, be.z) == (1, 0, 0)


# --- block-entity round-trips --------------------------------------------

def _sign(x, y, z, text):
    return BlockEntity(x, y, z, "minecraft:oak_sign", Compound({
        "is_waxed": Byte(0),
        "front_text": Compound({"messages": nbtlib.List[String]([String(text)])}),
    }))


def test_cells_roundtrip_preserves_block_entity(tmp_path):
    cells = [[["minecraft:oak_sign[rotation=0]"]]]
    be = _sign(0, 0, 0, '{"text":"hello"}')
    path = tmp_path / "sign.schem"
    write_schem_cells(cells, path, V2612, block_entities=[be])

    got = read_schem(path).block_entities
    assert len(got) == 1
    assert (got[0].x, got[0].y, got[0].z) == (0, 0, 0)
    assert got[0].id == "minecraft:oak_sign"
    assert str(got[0].data["front_text"]["messages"][0]) == '{"text":"hello"}'


def test_grid_roundtrip_preserves_block_entity_position(tmp_path):
    grid = np.zeros((2, 3, 4), dtype=np.int16)  # (height, length, width)
    grid[1, 2, 3] = 1
    palette = {"minecraft:air": 0, "minecraft:chest[facing=north]": 1}
    be = BlockEntity(3, 1, 2, "minecraft:chest", Compound({"LootTable": String("minecraft:chests/x")}))
    path = tmp_path / "chest.schem"
    write_schem_grid(grid, palette, path, LATEST, block_entities=[be])

    got = read_schem(path).block_entities
    assert len(got) == 1
    assert (got[0].x, got[0].y, got[0].z) == (3, 1, 2)
    assert got[0].id == "minecraft:chest"


# --- v3 container --------------------------------------------------------

def test_cells_and_grids_are_written_as_v3_with_the_target_data_version(tmp_path):
    write_schem_cells([[["minecraft:stone"]]], tmp_path / "cells.schem", LATEST)
    write_schem_grid(np.zeros((1, 1, 1), np.int16), {"minecraft:stone": 0}, tmp_path / "grid.schem", LATEST)

    for name in ("cells", "grid"):
        schem = nbtlib.load(tmp_path / f"{name}.schem")["Schematic"]   # v3 nests everything under this
        assert (int(schem["Version"]), int(schem["DataVersion"])) == (3, LATEST)
        assert "Data" in schem["Blocks"] and "BlockData" not in schem


def test_reader_round_trips_written_cells(tmp_path):
    # The render step reads schematics straight back after extraction.
    cells = [[["minecraft:stone", "minecraft:air"]], [["minecraft:oak_planks", "minecraft:stone"]]]
    path = tmp_path / "round.schem"
    write_schem_cells(cells, path, V2612, offset=(0, -2, 0))
    assert read_tile(path) == Tile(cells, ground_offset=2)


def test_a_palette_of_more_than_a_bytes_worth_round_trips(tmp_path):
    grid = np.arange(400, dtype=np.int16).reshape(2, 10, 20)
    path = tmp_path / "many.schem"
    write_schem_grid(grid, {f"minecraft:block_{index}": index for index in range(400)}, path, V2612)

    schem = read_schem(path)
    assert (schem.grid == grid).all()
    assert schem.states[399] == "minecraft:block_399"


def test_road_asset_loaders_keep_network_tiles_fill_props_and_ground_fill_separate(tmp_path):
    write_schem_cells(
        [[["minecraft:stone"]]],
        str(tmp_path / "02_big_2x2_I.schem"),
        V2612,
        offset=(0, -1, 0),
    )
    write_schem_cells(
        [[["minecraft:oak_log"]]],
        str(tmp_path / "15_fill_1x1_A.schem"),
        V2612,
        offset=(0, -2, 0),
    )
    write_schem_cells(
        [[["minecraft:moss_block"]]],
        str(tmp_path / "18_empty_fill.schem"),
        V2612,
        offset=(0, -3, 0),
    )
    pieces = road_pieces.load_road_pieces(str(tmp_path))

    assert set(pieces.tiles) == {"02"}
    assert pieces.tiles["02"].ground_offset == 1
    assert len(pieces.fill_props) == 1
    assert pieces.fill_props[0].ground_offset == 2
    assert pieces.ground_fill.ground_offset == 3


def test_building_assembly_uses_piece_shape_not_placement_type(tmp_path):
    write_schem_cells([[["minecraft:bottom"]]], str(tmp_path / "001_bottom.schem"), V2612)
    write_schem_cells([[["minecraft:middle"]]], str(tmp_path / "001_middle.schem"), V2612)
    write_schem_cells([[["minecraft:top"]]], str(tmp_path / "001_top.schem"), V2612)
    write_schem_cells([[["minecraft:whole"]]], str(tmp_path / "002.schem"), V2612)

    stacked = catalog.assemble(str(tmp_path), "001", 2, {
        "001": {"type": 1, "pieces": {"bottom": 1, "middle": 1, "top": 1}},
    })
    whole = catalog.assemble(str(tmp_path), "002", 0, {
        "002": {"type": 2, "pieces": {"whole": 1}},
    })

    assert [layer[0][0] for layer in stacked.cells] == [
        "minecraft:bottom",
        "minecraft:middle",
        "minecraft:middle",
        "minecraft:top",
    ]
    assert whole.cells == [[["minecraft:whole"]]]


def test_building_pieces_are_reread_after_a_new_extraction(tmp_path):
    # The app is one process: a second extraction rewrites the same 001.schem,
    # and every later read must see the new building, not the cached old one.
    entries = {"001": {"type": 1, "pieces": {"whole": 1}}}
    write_schem_cells([[["minecraft:quartz_block"]]], str(tmp_path / "001.schem"), V2612)
    assert catalog.assemble(str(tmp_path), "001", 0, entries).cells == [[["minecraft:quartz_block"]]]

    write_schem_cells([[["minecraft:mossy_cobblestone"]]], str(tmp_path / "001.schem"), V2612)
    assert catalog.assemble(str(tmp_path), "001", 0, entries).cells == [[["minecraft:mossy_cobblestone"]]]


# --- city ground fill ----------------------------------------------------

def _fill_first_cell(tile):
    """Ground-fill a 12x12 grid with ``ground_y=3``; return its first cell's columns."""
    grid = np.zeros((6, 12, 12), dtype=np.int16)
    assemble._place_ground_fill(
        grid, {"minecraft:air": 0}, np.zeros((12, 12), dtype=bool), cells=[(0, 0)], ground_y=3, tile=tile,
    )
    start = assemble._PLAYER_ANCHOR_MARGIN
    return grid[:, start:start + CELL, start:start + CELL]


def test_city_ground_fill_tops_out_at_the_shared_ground_plane():
    cell = _fill_first_cell(Tile([[["minecraft:moss_block"]]]))

    assert np.count_nonzero(cell[3]) == CELL ** 2
    assert np.count_nonzero(cell[2]) == 0


def test_city_ground_fill_ground_offset_sinks_the_tile_below_the_plane():
    cell = _fill_first_cell(Tile([[["minecraft:oak_planks"]]], ground_offset=1))

    assert np.count_nonzero(cell[2]) == CELL ** 2


def test_fill_props_leave_the_cells_a_building_touches_to_the_ground_fill():
    grid = np.zeros((6, 1 + 2 * CELL, 1 + 2 * CELL), dtype=np.int16)
    build_mask = np.zeros(grid.shape[1:], dtype=bool)
    build_mask[3, 3] = True   # in the first cell
    prop = Tile([[["minecraft:grass_block"] * CELL] * CELL])

    left, _entities = assemble._place_fillers(
        grid, {"minecraft:air": 0}, build_mask, [(0, 0), (1, 0)], 3, [prop], random.Random(1),
    )

    assert left == [(0, 0)]
    assert np.count_nonzero(grid) == CELL ** 2
