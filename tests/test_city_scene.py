"""The city the Build tab puts up while it builds: its pieces, put together as the page does, are the city's render."""

import numpy as np
from PIL import Image

from citygen.core.assemble import assemble_city, build_road_grid
from citygen.core.city_layout import plan_city
from citygen.core.city_scene import pack, piece_pictures, plan_scene
from citygen.core.road_network import gen_networks, iter_tile_catalogue, make_size
from citygen.core.road_pieces import RoadPieces
from citygen.settings import Algo, CELL
from citygen.tools.catalog import new_entry, piece_path
from citygen.tools.render_isometric import render_grid_visible_iso, trim_to_content
from citygen.tools.schem import Tile, write_sponge_schem_cells

SEED, FINE = 7, 24


def box(width, depth, *layers):
    """Cells of one block a layer, from the bottom."""
    return [[[f"minecraft:{block}"] * width for _z in range(depth)] for block in layers]


def road_tile(ports, name):
    """A tile whose road reaches the edges it should, on stone."""
    across, down = {"big": (2, 2), "sma": (1, 1), "mix": (2, 1)}[name[3:6]]
    if name[3:6] == "mix" and {direction for direction, size in ports if size == "b"} & {"E", "W"}:
        across, down = 1, 2
    width, depth = across * CELL, down * CELL
    deck = box(width, depth, "stone")[0]
    for direction, _size in ports:
        for step in range(max(width, depth) // 2 + 1):
            x, z = {"N": (width // 2, step), "S": (width // 2, depth - 1 - step),
                    "W": (step, depth // 2), "E": (width - 1 - step, depth // 2)}[direction]
            if 0 <= x < width and 0 <= z < depth:
                deck[z][x] = "minecraft:gray_concrete"
    return Tile(width, 1, depth, [deck], 0)


def extracted(folder):
    """A small set: every road tile, a tree, the ground, a house and a tower."""
    tiles = {name[:2]: road_tile(ports, name) for _layer, ports, name in iter_tile_catalogue()}
    tree = box(CELL, CELL, "grass_block", "air", "air")
    tree[1][4][2] = tree[2][4][2] = "minecraft:oak_log"
    roads = RoadPieces(tiles, [Tile(CELL, 3, CELL, tree, 0)], Tile(1, 1, 1, box(1, 1, "grass_block"), 0))
    house = box(12, 8, "dirt", "bricks", "bricks", "oak_planks")
    house[3][0][0] = "minecraft:gold_block"   # lopsided, so a wrong turn shows
    catalog = {
        "001": new_entry(1, [12, 8], [0, 0, 0], 0, {"whole": 4}),
        "002": new_entry(1, [9, 16], [0, 0, 0], 0, {"bottom": 3, "middle": 2, "top": 1}, [2, 6]),
    }
    pieces = {
        ("001", "whole"): house, ("002", "bottom"): box(9, 16, "stone", "stone", "bricks"),
        ("002", "middle"): box(9, 16, "bricks", "glass"), ("002", "top"): box(9, 16, "stone"),
    }
    for (number, part), cells in pieces.items():
        write_sponge_schem_cells(cells, piece_path(str(folder), number, part), 4903)
    return roads, catalog


def test_the_pieces_in_place_are_the_citys_render(tmp_path):
    roads, catalog = extracted(tmp_path)
    algo = Algo(fine=FINE, pad_big=2, pad_small=2, gap_big=3)
    network = gen_networks(SEED, make_size(FINE), algo)
    _lots, placements = plan_city(SEED, network, catalog, algo)
    assert {placement.building.num for placement in placements} == {"001", "002"}

    sheet, places = pack(piece_pictures(roads, catalog, str(tmp_path)))
    scene = plan_scene(SEED, network, placements, catalog, roads, places)
    city = Image.new("RGBA", (scene["width"], scene["height"]))
    for _when, land, parts in scene["items"]:
        drawn = land + parts
        for i in range(0, len(drawn), 3):
            x, y, width, height = scene["pictures"][drawn[i]]
            city.alpha_composite(sheet.crop((x, y, x + width, y + height)), (drawn[i + 1], drawn[i + 2]))

    grid, palette, _ground, _entities = assemble_city(
        SEED, build_road_grid(network, roads.tiles), placements, catalog, roads, str(tmp_path), lambda n: None,
    )
    grid[:, 0, 0] = 0   # the anchor column, which isn't part of the picture
    render = trim_to_content(render_grid_visible_iso(grid, {index: state for state, index in palette.items()}))

    assert city.size == render.size
    x, y, width, height = scene["land"]   # the ground's own corners are ground, and there's none beyond them
    assert width == FINE * CELL * 4
    assert city.getpixel((x + 2, y + FINE * CELL))[3] and not city.getpixel((x - 1, y + FINE * CELL))[3]
    assert city.getchannel("A").getbbox()[3] == y + height
    differing = (np.array(city) != np.array(render)).any(axis=2).mean()
    assert differing < 0.01   # the buried edges of buildings at the city's own edge


def test_the_city_goes_up_as_evenly_as_the_build_goes(tmp_path):
    roads, catalog = extracted(tmp_path)
    algo = Algo(fine=FINE, pad_big=2, pad_small=2, gap_big=3)
    network = gen_networks(SEED, make_size(FINE), algo)
    _lots, placements = plan_city(SEED, network, catalog, algo)
    _sheet, places = pack(piece_pictures(roads, catalog, str(tmp_path)))
    items = plan_scene(SEED, network, placements, catalog, roads, places)["items"]

    # A cell of land is a cell of the city, so at any point as much of it stands as the build has done.
    land = [when for when, cells, _parts in items for _cell in range(len(cells) // 3)]
    assert len(land) == FINE ** 2
    for done in (0.1, 0.25, 0.5, 0.75, 0.9):
        assert abs(sum(when <= done for when in land) / len(land) - done) < 0.05
