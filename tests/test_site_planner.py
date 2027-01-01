"""The landing page plans its cities in JavaScript (src/site/scripts/city-planner.js): the same seed must give the app's own city.

Needs Node.js, which nothing else here does; without it, the comparison is skipped.
"""
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from itertools import zip_longest
from pathlib import Path

from citygen.core.city_layout import filler_rng, plan_city, seat, stack_height_rng
from citygen.core.road_network import gen_networks, iter_placements, iter_tile_catalogue, rot_ports
from citygen.settings import Algo, CELL
from citygen.tools.catalog import middle_count, STACK_PARTS, WHOLE

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "src" / "site"
PLANNER = SITE / "assets" / "city-planner"
SEEDS = (0, 5, 7, 2758, 123456789, 1068557444, 2147483647)
CITIES = [(seed, fine, gap) for seed in SEEDS for fine in (40, 60, 80) for gap in (3, 5, 7)]

PLAN = """
import { readFileSync } from "node:fs";
import { planCity } from "./planner.mjs";
const { set, cities } = JSON.parse(readFileSync(0, "utf8"));
console.log(JSON.stringify(cities.map(([seed, fine, gap]) => {
  const { items, placed } = planCity(seed, fine, gap, set);
  const of = kind => items.filter(item => item.kind === kind);
  return {
    roads: of("road").map(({ x, y, parts }) => [x, y, parts[0][0]]).sort((a, b) => a[1] - b[1] || a[0] - b[0]),
    buildings: of("building").map(({ bx, bz, parts }, i) => [placed[i].b.id, placed[i].facing, bx, bz, parts.length]),
    trees: of("tree").map(({ x, y, parts }) => [x, y, parts[0][0]]),
  };
})));
"""


def load_set(name):
    return json.loads((PLANNER / f"city-{name}.json").read_text(encoding="utf-8"))


def app_catalog(data):
    """The page's compact catalog as the app's own."""
    catalog = {}
    for number, (kind, width, depth, ground, heights, stack) in data["cat"].items():
        parts = STACK_PARTS if len(heights) == 3 else (WHOLE,)
        catalog[number] = {"type": kind, "size": [width, depth], "ground_offset": ground,
                           "pieces": dict(zip(parts, heights)), **({"stack": stack} if stack else {})}
    return catalog


def tile_footprint(prefix, rotation):
    """The fine cells a road tile takes, across and down."""
    layer, base = next((layer, base) for layer, base, name in iter_tile_catalogue() if name[:2] == prefix)
    if layer != "mixed":
        return (2, 2) if layer == "big" else (1, 1)
    avenue = {direction for direction, size in rot_ports(base, rotation) if size == "b"}
    return (2, 1) if avenue & {"N", "S"} else (1, 2)


def app_city(seed, fine, gap, catalog, fill_props):
    """What the app would build, in the terms of PLAN's answer."""
    algo = Algo(fine=fine, gap_mixed=gap)
    net = gen_networks(seed, algo)

    roads = {}   # by cell, as each tile is stamped over the ones before it
    for prefix, rotation, fx, fy in iter_placements(net):
        wide, deep = tile_footprint(prefix, rotation)
        for z in range(deep):
            for x in range(wide):
                roads[fx + x, fy + z] = f"r{prefix}/{rotation}/{x}{z}"

    placements = plan_city(seed, net, catalog, algo)
    heights = stack_height_rng(seed)
    buildings, built = [], set()
    for placement in placements:
        entry = catalog[placement.building.num]
        width, depth = entry["size"]
        middles = middle_count(entry, heights)
        turns, (bx, bz) = seat(placement, width, depth)
        if turns % 2:
            width, depth = depth, width
        buildings.append([placement.building.num, placement.facing, bx, bz, 2 + middles if "top" in entry["pieces"] else 1])
        built |= {(x, z) for x in range(bx // CELL, (bx + width - 1) // CELL + 1)
                  for z in range(bz // CELL, (bz + depth - 1) // CELL + 1)}

    rng, trees = filler_rng(seed), []
    for y in range(fine):
        for x in range(fine):
            if (x, y) not in net.road_cells and (x, y) not in built:
                trees.append([x, y, f"f{rng.choice(range(fill_props))}/{rng.randint(0, 3)}"])
    return {
        "roads": [[x, y, key] for (x, y), key in sorted(roads.items(), key=lambda item: item[0][::-1])],
        "buildings": buildings,
        "trees": trees,
    }


class SitePlannerTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "needs Node.js")
    def test_the_page_plans_the_apps_cities(self):
        with tempfile.TemporaryDirectory() as folder:
            shutil.copyfile(SITE / "scripts" / "city-planner.js", Path(folder) / "planner.mjs")
            (Path(folder) / "plan.mjs").write_text(PLAN, encoding="utf-8")
            for name in ("modern", "medieval"):
                data = load_set(name)
                result = subprocess.run(
                    ["node", "plan.mjs"], cwd=folder, input=json.dumps({"set": data, "cities": CITIES}),
                    capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                catalog = app_catalog(data)
                for city, page in zip(CITIES, json.loads(result.stdout), strict=True):
                    app = app_city(*city, catalog, len(data["fill_off"]))
                    for part in app:   # the first difference only: printing whole cities side by side takes minutes
                        different = next((pair for pair in zip_longest(page[part], app[part]) if pair[0] != pair[1]), None)
                        self.assertIsNone(different, f"{part} differ (page, app) in {name} {city}")


class SiteFilesTests(unittest.TestCase):
    def test_each_sets_road_tiles_are_the_apps(self):
        # packaging/site_buildings.py writes them; a change to the app's table needs the sets made again.
        app = {}
        for layer, ports, name in iter_tile_catalogue():
            connections = {direction if size == "b" else direction.lower() for direction, size in ports}
            app.setdefault(layer, []).append((name[:2], connections))
        for name in ("modern", "medieval"):
            tiles = {layer: [(tile, set(ports)) for tile, ports in rows] for layer, rows in load_set(name)["tiles"].items()}
            self.assertEqual(tiles, app, name)

    def test_everything_the_pages_name_is_there(self):
        page = "".join((SITE / name).read_text(encoding="utf-8") for name in ("index.html", "tutorial.html"))
        page = page.replace("sample-world.zip", "")   # build_site.py makes it
        styles = (SITE / "scripts" / "both-pages.css", SITE / "scripts" / "tutorial.css")
        links = re.findall(r'(?:src|href)="((?:scripts/|assets/|embedded/|shared/|app-icon)[^"]+)"', page)   # where build_site.py puts them
        wanted = {ROOT / "src" / ("shared/app-icon.svg" if name == "app-icon.svg" else name if name.startswith("shared/") else f"site/{name}")
                  for name in links}
        wanted |= {css.parent / name for css in styles for name in re.findall(r"url\(([^)]+)\)", css.read_text(encoding="utf-8"))}
        wanted |= {PLANNER / name for set_name in re.findall(r'<option value="([a-z]+)"', page)
                   for name in (f"city-{set_name}.json", f"sprites-{set_name}.webp")}
        self.assertGreater(len(wanted), 25)
        self.assertEqual([], sorted(str(path) for path in wanted if not path.is_file()))


if __name__ == "__main__":
    unittest.main()
