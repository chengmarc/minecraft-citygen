"""Make what the landing page (src/index.html, citygen.chengmarc.com) shows but nobody draws, in src/site/rendered/:

    city-<set>.json, sprites-<set>.webp   each building set as src/site/planner.js and site.js use it: the pieces'
                                          sizes and heights, and a sprite of every piece in its four turns
    pieces.webp, town*.webp               the medieval town going through the app's tabs
    ground-*.png                          the earth under the page

and, in folders a run leaves standing, src/site/blocks/: the blocks the page teaches with, marker-*.png and
facing-south.png; and src/site/photos/: ingame*.webp, the pictures in docs/pics/, smaller.

They come from the app's own pipeline, run on the cities in scenes.json, so the page shows the pieces the app has.
Git keeps them, because the site is served straight from the repo and the host can't run the pipeline. Run it again
after changing the sample world, the block colours, the isometric renderer or docs/pics/ingame*.png:

    python promo/generator/landing_page.py

It takes about a minute. Like replay_scenes.py it clears appdata/, so it refuses to run with the app open.
"""

from __future__ import annotations

import json
import random
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

import replay_scenes   # it also puts src/ on sys.path
from citygen import paths
from citygen.core.assemble import _schem_offsets
from citygen.core.road_pieces import load_road_pieces
from citygen.gui import files
from citygen.settings import CELL
from citygen.tools import blocks
from citygen.tools.catalog import piece, read_catalog
from citygen.tools.render_isometric import (
    cells_to_grid, ISO_MARGIN, render_grid_visible_iso,
)
from citygen.tools.schem import rot_tile, Tile

ROOT = Path(__file__).resolve().parents[2]
RENDERED = ROOT / "src" / "site" / "rendered"
BLOCKS = ROOT / "src" / "site" / "blocks"
PHOTOS = ROOT / "src" / "site" / "photos"
SETS = {"modern": "promo", "medieval": "town"}   # each building set: the scene in scenes.json that uses it
ATLAS_WIDTH = 2400


def save_webp(image, name, folder=RENDERED, **options):
    image.save(folder / name, "WEBP", method=6, **options)


# --- The building sets

_RIM = "site:rim"   # a stand-in block around a building's buried rows, erased from its sprite
_RIM_SHADES = (255, 214, 183)   # its colour's red and blue on the renderer's three faces
blocks.COLORS[_RIM] = (255, 0, 255)


def sprite(tile, buried=0):
    """``tile`` at the scale the app renders a city in, as (image, dx, dy) from its back corner at its foot.

    The lowest ``buried`` rows are under the ground, so what would show of their two near sides is left out. None if
    the tile is all air.
    """
    width, height, length, states, grid = cells_to_grid(tile.cells)
    if not grid.any():
        return None
    if buried:
        rim = max(states) + 1
        states[rim] = _RIM
        rimmed = np.zeros((height, length + 1, width + 1), np.int32)
        rimmed[:, :length, :width] = grid
        rimmed[:buried, length, :] = rim
        rimmed[:buried, :, width] = rim
        grid, length = rimmed, length + 1
    image = render_grid_visible_iso(grid, states)
    if buried:
        pixels = np.array(image)
        red, green, blue = (pixels[..., channel] for channel in range(3))
        pixels[(green == 0) & (red == blue) & np.isin(red, _RIM_SHADES)] = 0
        image = Image.fromarray(pixels)
    box = image.getchannel("A").getbbox()
    return image.crop(box), box[0] - (ISO_MARGIN + length * 2), box[1] - (ISO_MARGIN + height * 3)


def set_sprites(roads, catalog):
    """Every sprite of the extracted set, by the key planner.js asks for it with."""
    sprites = {}

    def add(key, tile, buried=0):
        made = sprite(tile, buried)
        if made:
            sprites[key] = made

    def add_turns(key, tile, buried=0):
        for turn in range(4):
            add(f"{key}/{turn}", rot_tile(tile, turn), buried)

    offsets = _schem_offsets(roads.tiles)
    for prefix, tile in roads.tiles.items():   # one sprite per cell, so a crossing can cover part of an avenue
        for turn in range(4):
            turned = rot_tile(tile, (turn - offsets[prefix]) % 4)
            for z in range(turned.length // CELL):
                for x in range(turned.width // CELL):
                    cells = [[row[x * CELL:(x + 1) * CELL] for row in layer[z * CELL:(z + 1) * CELL]]
                             for layer in turned.cells]
                    add(f"r{prefix}/{turn}/{x}{z}", Tile(CELL, turned.height, CELL, cells))
    for index, prop in enumerate(roads.fill_props):
        add_turns(f"f{index}", prop)
    ground = roads.ground_fill   # a small pattern, repeated over the cell
    add("g", Tile(CELL, ground.height, CELL, [
        [[layer[z % ground.length][x % ground.width] for x in range(CELL)] for z in range(CELL)]
        for layer in ground.cells
    ]))
    for number, entry in catalog.items():
        for part in entry["pieces"]:
            buried = min(entry["ground_offset"] + 1, entry["pieces"][part]) if part in ("whole", "bottom") else 0
            add_turns(f"b{number}{part[0]}", piece(paths.BUILDS_SCHEM, number, part), buried)
    return sprites


def pack(sprites):
    """The sprites on one sheet, each picture once, and {key: [x, y, width, height, dx, dy]}."""
    index_of, pictures, which = {}, [], {}
    for key, (image, dx, dy) in sprites.items():
        index = index_of.setdefault((image.size, image.tobytes()), len(pictures))
        if index == len(pictures):
            pictures.append(image)
        which[key] = index, dx, dy
    corners = {}
    x = y = row = 0
    for index in sorted(range(len(pictures)), key=lambda i: -pictures[i].height):
        width, height = pictures[index].size
        if x + width + 1 > ATLAS_WIDTH:
            x, y, row = 0, y + row + 1, 0
        corners[index] = x, y
        x, row = x + width + 1, max(row, height)
    sheet = Image.new("RGBA", (ATLAS_WIDTH, y + row))
    for index, corner in corners.items():
        sheet.paste(pictures[index], corner)
    return sheet, {key: [*corners[index], *pictures[index].size, dx, dy] for key, (index, dx, dy) in which.items()}


def make_set(name):
    """The set just extracted into appdata/, as the page's planner and drawing need it."""
    roads, catalog = load_road_pieces(paths.ROADS_SCHEM), read_catalog(paths.BUILD_CATALOG)
    sheet, places = pack(set_sprites(roads, catalog))
    save_webp(sheet, f"sprites-{name}.webp", lossless=True, quality=100)
    data = {
        "road_off": next(iter(roads.tiles.values())).ground_offset,
        "fill_off": [prop.ground_offset for prop in roads.fill_props],
        "g_off": roads.ground_fill.ground_offset,
        # id: [type, width, depth, ground offset, the pieces' heights, the range of middle pieces]
        "cat": {number: [entry["type"], *entry["size"], entry["ground_offset"], list(entry["pieces"].values()),
                         entry.get("stack")] for number, entry in catalog.items()},
        "spr": places,
    }
    (RENDERED / f"city-{name}.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8",
                                                newline="\n")


# --- The pictures


def make_pieces():
    """Every building of the set, then its first 17 road pieces, 7 to a row, as index.html's data-from and data-count."""
    def renders(folder, pattern):
        return sorted(Path(folder).glob(pattern))

    buildings, road_pieces = renders(paths.BUILDS_RENDERS, "0*.png"), renders(paths.ROADS_RENDERS, "[01]*.png")[:17]
    if (len(buildings), len(road_pieces)) != (28, 17):
        raise SystemExit(f"{len(buildings)} buildings and {len(road_pieces)} road pieces: index.html expects 28 and 17.")
    cell, across = 200, 7
    pieces = buildings + road_pieces
    sheet = Image.new("RGBA", (across * cell, -(-len(pieces) // across) * cell))
    for index, path in enumerate(pieces):
        image = Image.open(path).convert("RGBA")
        image = image.crop(image.getchannel("A").getbbox())
        scale = min(184 / image.width, 184 / image.height, 1.6)
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
        left, top = index % across * cell, index // across * cell
        sheet.paste(image, (left + cell // 2 - image.width // 2, top + 192 - image.height), image)
    save_webp(sheet, "pieces.webp", quality=88)


def make_town(scene_pictures):
    for picture, name in (("grid", "town-roads"), ("city-preview", "town-layout"), ("city-render", "town")):
        save_webp(Image.open(scene_pictures / f"{picture}.png"), f"{name}.webp", lossless=True)


def make_photos():
    for number in range(1, 5):
        photo = Image.open(ROOT / "docs" / "pics" / f"ingame{number}.png").convert("RGB")
        save_webp(photo, f"ingame{number}.webp", PHOTOS, quality=88 if number == 1 else 84)


# --- The ground: 16-pixel blocks, in the app icon's colours

DIRT = ["6f4420", "684020", "754a25", "5f3a1b", "7c502a"]
STONE = ["55555a", "4f4f54", "5b5b60", "494a4f", "606066"]
BEDROCK = ["2b2b2f", "26262a", "323237", "3a3a40", "212125"]
GRASS = ["5cbf2a", "52b225", "47a31f", "6bcf35"]
GRASS_TIP = "3d921d"
MARKERS = {   # its colours, its dark edge, its light edge
    "gold": (["f8d33a", "f2c628", "fde164"], "c48a17", "fff3a0"),
    "diamond": (["62e0d8", "54d3cc", "86efe8"], "2a9ea0", "d2fffb"),
    "emerald": (["2fcf62", "25bf55", "55e384"], "0f8a3b", "a5ffc2"),
}


def rgba(code):
    return (*bytes.fromhex(code), 255)


def block(rng, colours, weights, clumps):
    image = Image.new("RGBA", (16, 16))
    for y in range(16):
        for x in range(16):
            image.putpixel((x, y), rgba(rng.choices(colours, weights)[0]))
    for _ in range(clumps):   # two pixels wide
        x, y = rng.randrange(15), rng.randrange(16)
        colour = rgba(rng.choice(colours))
        image.putpixel((x, y), colour)
        image.putpixel((x + 1, y), colour)
    return image


def make_ground():
    rng = random.Random(11)

    def dirt():
        return block(rng, DIRT, [8, 5, 4, 2, 1], 18)

    def stone():
        return block(rng, STONE, [8, 6, 5, 2, 1], 30)

    def bedrock():
        return block(rng, BEDROCK, [5, 5, 4, 2, 3], 40)

    def either(below, above, chances):   # more of what's below in each row down
        return lambda row: below() if rng.random() < chances[row] else above()

    def sheet(name, across, down, make):
        image = Image.new("RGBA", (across * 16, down * 16))
        for row in range(down):
            for column in range(across):
                image.paste(make(row), (column * 16, row * 16))
        image.convert("P", palette=Image.Palette.ADAPTIVE, colors=32).save(RENDERED / f"ground-{name}.png", optimize=True)

    sheet("dirt", 8, 8, lambda _row: dirt())
    sheet("stone", 8, 8, lambda _row: stone())
    sheet("dirt-stone", 24, 3, either(stone, dirt, (.15, .5, .85)))
    sheet("stone-bedrock", 24, 3, either(bedrock, stone, (.2, .6, 1)))
    sheet("bedrock", 8, 4, lambda _row: bedrock())

    grass = Image.new("RGBA", (256, 8))   # hanging over the dirt, each column its own length
    length = 3
    for x in range(grass.width):
        if x % rng.choice([1, 2, 2]) == 0:
            length = max(1, min(7, length + rng.choice([-3, -2, -1, 1, 2, 3])))
        for y in range(length):
            grass.putpixel((x, y), rgba(rng.choice(GRASS) if y < length - 1 else GRASS_TIP))
    grass.save(RENDERED / "ground-grass.png", optimize=True)

    for name, (colours, dark, light) in MARKERS.items():
        image = block(rng, colours, [6, 4, 2], 6)
        for i in range(16):
            for pixel in ((i, 0), (0, i)):
                image.putpixel(pixel, rgba(light))
            for pixel in ((i, 15), (15, i)):
                image.putpixel(pixel, rgba(dark))
        image.save(BLOCKS / f"marker-{name}.png", optimize=True)


SOUTH = ["ece6dd", "e4ddd3", "f2ede5", "ddd5ca"], "b8aea0", "fcfaf6"   # quartz: its colours, dark edge, light edge
SOUTH_ARROW = ["......oooo......",   # rows 2 to 13: '#' the arrow, 'o' its outline
               "......o##o......",
               "......o##o......",
               "......o##o......",
               "......o##o......",
               "......o##o......",
               "...oooo##oooo...",
               "...o########o...",
               "....o######o....",
               ".....o####o.....",
               "......o##o......",
               ".......oo......."]


def make_south():
    """A quartz block with an arrow pointing down the page, south: the way every building faces."""
    rng = random.Random(7)
    (colours, dark, light), image = SOUTH, Image.new("RGBA", (16, 16))
    for y in range(16):
        for x in range(16):
            image.putpixel((x, y), rgba(colours[rng.randrange(4)]))
    for i in range(16):
        for pixel in ((i, 0), (0, i)):
            image.putpixel(pixel, rgba(light))
        for pixel in ((i, 15), (15, i)):
            image.putpixel(pixel, rgba(dark))
    for row, line in enumerate(SOUTH_ARROW):
        for x, mark in enumerate(line):
            if mark != ".":
                image.putpixel((x, row + 2), rgba("2f5274" if mark == "#" else "1d3a57"))
    image.save(BLOCKS / "facing-south.png", optimize=True)


def main():
    if replay_scenes.app_is_open():
        raise SystemExit(f"Close {paths.APP_NAME} first: rebuilding the cities clears appdata/ underneath it.")
    scenes = json.loads(replay_scenes.SCENES.read_text(encoding="utf-8"))
    shutil.rmtree(RENDERED, ignore_errors=True)
    RENDERED.mkdir(parents=True)
    for name, scene in SETS.items():
        pictures = replay_scenes.replay(scene, scenes[scene])
        make_set(name)
        if name == "medieval":
            make_pieces()
            make_town(pictures)
        print(f"{name}: done", flush=True)
    files.clear_pipeline_artifacts()
    PHOTOS.mkdir(exist_ok=True)
    make_photos()
    BLOCKS.mkdir(exist_ok=True)
    make_ground()
    make_south()
    for path in sorted(RENDERED.iterdir()):
        print(f"{path.relative_to(ROOT).as_posix()}  {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
