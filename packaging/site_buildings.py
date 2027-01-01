"""Make what the landing page (src/site/index.html, citygen.chengmarc.com) shows but nobody draws, in src/site/assets/city-planner/:

    city-<set>.json, sprites-<set>.webp   each building set as the page's city-planner.js and home-page.js use it: the pieces'
                                          sizes and heights, and a sprite of every piece in its four turns

and, in a folder a run leaves standing, src/site/assets/blocks/: the blocks the page teaches with, marker-*.png and
facing-south.png.

They come from the app's own pipeline, run on the cities in content/cities/scenes.json, so the page shows the pieces the app has.
Git keeps them, because the site is served straight from the repo and the host can't run the pipeline. Run it again
after changing the sample world, the block colours or the isometric renderer:

    python packaging/site_buildings.py

It takes about a minute. Like replay_scenes.py it clears appdata/, so it refuses to run with the app open.
"""

from __future__ import annotations

import json
import random
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "content" / "cities"))

import replay_scenes   # noqa: E402  it also puts src/ on sys.path
from citygen import paths   # noqa: E402
from citygen.core.city_scene import pack, piece_pictures   # noqa: E402
from citygen.core.road_network import iter_tile_catalogue   # noqa: E402
from citygen.core.road_pieces import load_road_pieces   # noqa: E402
from citygen.gui import files   # noqa: E402
from citygen.tools.catalog import read_catalog   # noqa: E402

PLANNER = ROOT / "src" / "site" / "assets" / "city-planner"
BLOCKS = ROOT / "src" / "site" / "assets" / "blocks"
SETS = {"modern": "promo", "medieval": "town"}   # each building set: the scene in scenes.json that uses it


def save_webp(image, name, folder=PLANNER, **options):
    image.save(folder / name, "WEBP", method=6, **options)


# --- The building sets


def road_tiles():
    """The app's road tiles by layer, for the page's planner: ``[prefix, connections]``, an avenue's in upper case."""
    layers = {}
    for layer, ports, name in iter_tile_catalogue():
        connections = [direction if size == "b" else direction.lower() for direction, size in ports]
        layers.setdefault(layer, []).append([name[:2], "".join(sorted(connections))])
    return layers


def make_set(name):
    """The set just extracted into appdata/, as the page's planner and drawing need it."""
    roads, catalog = load_road_pieces(paths.ROADS_SCHEM), read_catalog(paths.BUILD_CATALOG)
    sheet, places = pack(piece_pictures(roads, catalog, paths.BUILDS_SCHEM))
    save_webp(sheet, f"sprites-{name}.webp", lossless=True, quality=100)
    data = {
        "road_off": next(iter(roads.tiles.values())).ground_offset,
        "fill_off": [prop.ground_offset for prop in roads.fill_props],
        "g_off": roads.ground_fill.ground_offset,
        "tiles": road_tiles(),
        # id: [type, width, depth, ground offset, the pieces' heights, the range of middle pieces]
        "cat": {number: [entry["type"], *entry["size"], entry["ground_offset"], list(entry["pieces"].values()),
                         entry.get("stack")] for number, entry in catalog.items()},
        "spr": places,
    }
    (PLANNER / f"city-{name}.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8",
                                                newline="\n")


# --- The pictures


# --- The blocks the page teaches with, 16 pixels wide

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


def edged(image, dark, light):
    """A block lit from its top left: its first row and column ``light``, its last ``dark``."""
    for i in range(16):
        for pixel in ((i, 0), (0, i)):
            image.putpixel(pixel, rgba(light))
        for pixel in ((i, 15), (15, i)):
            image.putpixel(pixel, rgba(dark))
    return image


def make_markers():
    rng = random.Random(11)
    for name, (colours, dark, light) in MARKERS.items():
        edged(block(rng, colours, [6, 4, 2], 6), dark, light).save(BLOCKS / f"marker-{name}.png", optimize=True)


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
    edged(image, dark, light)
    for row, line in enumerate(SOUTH_ARROW):
        for x, mark in enumerate(line):
            if mark != ".":
                image.putpixel((x, row + 2), rgba("2f5274" if mark == "#" else "1d3a57"))
    image.save(BLOCKS / "facing-south.png", optimize=True)


def main():
    if replay_scenes.app_is_open():
        raise SystemExit(f"Close {paths.APP_NAME} first: rebuilding the cities clears appdata/ underneath it.")
    scenes = json.loads(replay_scenes.SCENES.read_text(encoding="utf-8"))
    shutil.rmtree(PLANNER, ignore_errors=True)
    PLANNER.mkdir(parents=True)
    for name, scene in SETS.items():
        replay_scenes.replay(scene, scenes[scene])
        make_set(name)
        print(f"{name}: done", flush=True)
    files.clear_pipeline_artifacts()
    BLOCKS.mkdir(exist_ok=True)
    make_markers()
    make_south()
    for path in sorted(PLANNER.iterdir()):
        print(f"{path.relative_to(ROOT).as_posix()}  {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
