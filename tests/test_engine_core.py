"""Core generation engine: road networks, city layout, isometric rendering."""
import unittest

import numpy as np

from citygen.core.city_layout import plan_city
from citygen.core.road_network import gen_networks, RoadNetwork
from citygen.settings import Algo
from citygen.tools.render_isometric import IsoScale, render_grid_visible_iso


class RoadNetworkTests(unittest.TestCase):
    def test_seeded_generation_is_stable(self):
        self.assertEqual(gen_networks(17, Algo(fine=40)), gen_networks(17, Algo(fine=40)))
        self.assertNotEqual(gen_networks(17, Algo(fine=40)), gen_networks(18, Algo(fine=40)))

    def test_generation_follows_the_algo_argument(self):
        default, sparse = gen_networks(17, Algo(fine=40)), gen_networks(17, Algo(fine=40, gap_small=10))

        self.assertNotEqual(default.small_rows.keys(), sparse.small_rows.keys())

    def test_an_odd_size_is_rounded_down(self):
        self.assertEqual(gen_networks(17, Algo(fine=41)), gen_networks(17, Algo(fine=40)))


def _entry(build_type, *size):
    return {"type": build_type, "size": list(size)}


def _plan(catalog, *, fine=6, avenue=True, **algo):
    """The placements on an empty ``fine`` x ``fine`` city with one road down its west side."""
    road = {(0, y) for y in range(fine)}
    net = RoadNetwork(fine, fine // 2, {}, {}, {}, {}, set(), road if avenue else set(), set(), road)
    return plan_city(5, net, catalog, Algo(**algo))


class CityLayoutTests(unittest.TestCase):
    def test_no_building_is_on_a_road_on_another_or_outside_the_city(self):
        catalog = {"001": _entry(1, 9, 9), "002": _entry(1, 12, 20), "003": _entry(2, 30, 18), "004": _entry(2, 9, 27)}
        for seed in range(12):
            net = gen_networks(seed, Algo(fine=40))
            placements = plan_city(seed, net, catalog, Algo(fine=40))
            cells = [cell for placement in placements for cell in placement.rect.cells()]

            self.assertGreater(len(placements), 20)
            self.assertEqual(len(cells), len(set(cells)))
            self.assertLessEqual(set(cells), {(x, y) for x in range(40) for y in range(40)} - net.road_cells)

    def test_a_landmark_is_placed_once_and_a_house_as_often_as_it_fits(self):
        placed = [placement.building.num for placement in _plan({"001": _entry(1, 9, 9), "010": _entry(2, 9, 9)})]

        self.assertEqual(placed.count("010"), 1)
        self.assertEqual(placed.count("001"), 5)

    def test_a_landmark_needs_an_avenue(self):
        self.assertEqual(_plan({"010": _entry(2, 9, 9)}, avenue=False), [])

    def test_landmarks_are_placed_largest_first(self):
        placements = _plan({"010": _entry(2, 9, 9), "020": _entry(2, 18, 18)}, landmark_spacing=0)

        self.assertEqual([p.building.num for p in placements], ["020", "010"])
        self.assertEqual(placements[0].rect, (1, 0, 2, 2))

    def test_landmarks_keep_their_distance(self):
        placements = _plan({num: _entry(2, 9, 9) for num in ("010", "011", "012")}, landmark_spacing=3)

        self.assertEqual([(p.building.num, p.rect) for p in placements], [("012", (1, 0, 1, 1)), ("011", (1, 3, 1, 1))])

    def test_a_banned_building_is_left_out_however_its_id_is_typed(self):
        placements = _plan({"001": _entry(1, 9, 9), "002": _entry(1, 9, 9)}, banned_buildings=frozenset({"1"}))

        self.assertEqual({p.building.num for p in placements}, {"002"})


class IsometricRendererTests(unittest.TestCase):
    def test_render_grid_visible_iso_draws_visible_blocks(self):
        inv = {0: "minecraft:air", 1: "minecraft:stone"}
        grid = np.zeros((2, 2, 2), dtype=np.int32)
        grid[0, 0, 0] = 1
        grid[0, 1, 0] = 1
        image = render_grid_visible_iso(grid, inv, IsoScale(8, 4, 4))

        self.assertGreater(image.getchannel("A").getextrema()[1], 0)


def test_render_colors_prefer_vivid_columns_and_fall_back_to_sampled_rgb(tmp_path, monkeypatch):
    # color_render.csv contract: renders use vivid_*; a row whose vivid_* is blank
    # (e.g. hand-added) still renders with its sampled r/g/b instead of vanishing.
    from citygen.tools import blocks as palette

    csv_path = tmp_path / "colors.csv"
    csv_path.write_text(
        "block_name,r,g,b,vivid_r,vivid_g,vivid_b\n"
        "minecraft:dirt,100,80,60,120,80,40\n"
        "minecraft:stone,90,90,90,,,\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(palette, "COLOR_RENDER_CSV", str(csv_path))

    assert palette.load_render_colors() == {"minecraft:dirt": (120, 80, 40), "minecraft:stone": (90, 90, 90)}


def test_contact_sheet_is_transparent_between_thumbnails(tmp_path):
    from PIL import Image

    from citygen.tools.contact_sheet import write_contact

    Image.new("RGBA", (20, 20), (200, 40, 40, 255)).save(tmp_path / "a.png")
    write_contact([("a", tmp_path / "a.png")], tmp_path / "sheet.png", lambda _done: None)

    with Image.open(tmp_path / "sheet.png") as sheet:
        assert sheet.mode == "RGBA"
        assert sheet.getpixel((sheet.width - 1, sheet.height - 1))[3] == 0   # an empty cell


def test_city_render_is_trimmed_to_what_is_drawn_with_its_margin():
    from PIL import Image

    from citygen.tools.render_isometric import ISO_MARGIN, trim_to_content

    image = Image.new("RGBA", (200, 300), (0, 0, 0, 0))
    image.paste((90, 120, 60, 255), (40, 150, 160, 280))   # the city, low on a tall canvas

    trimmed = trim_to_content(image)

    assert trimmed.size == (120 + 2 * ISO_MARGIN, 130 + 2 * ISO_MARGIN)
    assert trimmed.getchannel("A").getbbox() == (ISO_MARGIN, ISO_MARGIN, ISO_MARGIN + 120, ISO_MARGIN + 130)


def test_a_render_with_nothing_drawn_is_left_as_it_was():
    from PIL import Image

    from citygen.tools.render_isometric import trim_to_content

    assert trim_to_content(Image.new("RGBA", (5, 5))).size == (5, 5)
