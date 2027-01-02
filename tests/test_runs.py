"""The three runs the tabs start: extract, preview, build."""
from __future__ import annotations

import types
from pathlib import Path
from unittest import mock

import numpy as np
import pytest
from PIL import Image

from citygen import step1_extract, step2_build
from citygen.core.assemble import City
from citygen.core.road_pieces import load_road_pieces
from citygen.errors import RunFailure
from citygen.paths import DEFAULT_WORLD
from citygen.settings import ALGO, Area, ROAD_SETS, SAMPLE_STYLES
from citygen.tools import contact_sheet
from citygen.tools.world_reader import World


def _component(cuboid, *, ground_offset=0, emerald=(1, 64, 1)):
    return types.SimpleNamespace(
        cuboids=[cuboid], ground_offset=ground_offset, emerald=emerald, size=[3, 3],
    )


AREA = Area(0, 15, 0, 15)


# --- extract

PIECES = [f"{number:02d}" for number in (*range(1, 15), 18)]   # what every city needs


def test_road_pieces_are_named_by_their_sign_and_seated_by_their_ground_offset(tmp_path):
    component = _component((0, 2, 65, 70, 0, 2), ground_offset=2)
    signs = [" 02_big _2x2 _I ", *(name for name in PIECES if name != "02")]
    with mock.patch.object(step1_extract, "ROADS_SCHEM", str(tmp_path)), \
            mock.patch.object(step1_extract, "detect_marker_assets", return_value=[component] * len(signs)), \
            mock.patch.object(step1_extract, "sign_text_above", side_effect=signs), \
            mock.patch.object(step1_extract, "extract_cuboid", return_value=([[["minecraft:stone"]]], [])), \
            mock.patch.object(step1_extract, "write_schem_cells") as write_schem:
        step1_extract.extract_roads(object(), [AREA], 4790, lambda *report: None)

    first = write_schem.call_args_list[0]
    assert first.args[1] == str(tmp_path / "02_big_2x2_I.schem")
    assert first.kwargs["offset"] == (0, -2, 0)


def test_road_extraction_names_the_pieces_that_are_missing(tmp_path):
    signs = [name for name in PIECES if name not in ("03", "18")] + ["15_fill_1x1_A"]
    with mock.patch.object(step1_extract, "ROADS_SCHEM", str(tmp_path)), \
            mock.patch.object(step1_extract, "detect_marker_assets",
                              return_value=[_component((0, 2, 65, 70, 0, 2))] * len(signs)), \
            mock.patch.object(step1_extract, "sign_text_above", side_effect=signs), \
            mock.patch.object(step1_extract, "extract_cuboid", return_value=([[["minecraft:stone"]]], [])), \
            mock.patch.object(step1_extract, "write_schem_cells"):
        with pytest.raises(RunFailure) as failure:
            step1_extract.extract_roads(object(), [AREA], 4790, lambda *report: None)
    assert (failure.value.code, failure.value.detail) == ("missing_road_pieces", "03, 18")


@pytest.mark.parametrize("name", ROAD_SETS)
def test_each_road_set_that_comes_with_the_app_is_whole(name, tmp_path):
    with mock.patch.object(step1_extract, "ROADS_SCHEM", str(tmp_path)):
        step1_extract.extract_roads(World(DEFAULT_WORLD), [Area.between(*ROAD_SETS[name])], 4786, lambda *report: None)
    pieces = load_road_pieces(str(tmp_path))
    assert len({tile.ground_offset for tile in pieces.tiles.values()}) == 1
    assert pieces.fill_props


def test_road_extraction_clears_the_last_runs_pieces_even_when_it_finds_none(tmp_path):
    stale = tmp_path / "stale.schem"
    stale.write_text("old", encoding="utf-8")
    with mock.patch.object(step1_extract, "ROADS_SCHEM", str(tmp_path)), \
            mock.patch.object(step1_extract, "detect_marker_assets", return_value=[]):
        with pytest.raises(RuntimeError, match="found no assets"):
            step1_extract.extract_roads(object(), [AREA], 4790, lambda *report: None)
    assert not stale.exists()


def test_an_area_counts_the_chunks_it_touches_partly_and_below_zero():
    assert Area.between((16, 0, 15), (-1, 0, 0)).chunks() == [(-1, 0), (0, 0), (1, 0)]


def _sheets(folder):
    sheets = {name: str(folder / f"{name}.png") for name in ("roads", "houses", "landmarks")}
    for sheet in sheets.values():
        Path(sheet).write_bytes(b"the last run's")
    return sheets


def test_the_apps_roads_come_from_its_own_world_and_finding_no_buildings_fails(monkeypatch, tmp_path):
    used = []
    monkeypatch.setattr(step1_extract, "CONTACT_SHEETS", _sheets(tmp_path))
    monkeypatch.setattr(step1_extract, "BUILDS_SCHEM", str(tmp_path / "builds"))
    monkeypatch.setattr(step1_extract, "World", lambda save: save)
    monkeypatch.setattr(step1_extract, "extract_roads", lambda world, area, version, _progress: used.append((world, area, version)))
    monkeypatch.setattr(step1_extract, "detect_marker_assets", lambda *_args: [])
    monkeypatch.setattr(step1_extract, "render_contact_sheet", lambda _items, _render, _out, sheet, _progress: Path(sheet).write_bytes(b"new"))

    with pytest.raises(RunFailure) as failure:
        step1_extract.run("mine", {"road": "medieval", "house": [AREA], "landmark": []}, lambda *_report: None)

    assert used == [(DEFAULT_WORLD, [Area.between(*ROAD_SETS["medieval"])], 4786)]
    assert failure.value.code == "no_buildings"
    assert not list(tmp_path.glob("*.png"))   # so there's nothing to build from


def test_extraction_reports_its_steps_in_order(monkeypatch, tmp_path):
    def fake_extract_roads(_world, _box, _version, progress):
        progress("scan_roads", 1, 1)
        progress("road_pieces", 1, 1)

    def fake_extract_builds(_world, _region, kind, catalog, _version, progress):
        progress(f"scan_{kind}s", 1, 1)
        progress(f"{kind}_pieces", 1, 1)
        catalog[kind] = {}
        return []

    def fake_sheet(_items, _render_item, _out, _sheet, progress):
        progress(1, 1, "piece")

    monkeypatch.setattr(step1_extract, "CONTACT_SHEETS", _sheets(tmp_path))
    monkeypatch.setattr(step1_extract, "World", lambda save: save)
    monkeypatch.setattr(step1_extract, "extract_roads", fake_extract_roads)
    monkeypatch.setattr(step1_extract, "extract_builds", fake_extract_builds)
    monkeypatch.setattr(step1_extract, "clear_schems", lambda _folder: None)
    monkeypatch.setattr(step1_extract, "write_catalog", lambda *_args: None)
    monkeypatch.setattr(step1_extract, "render_contact_sheet", fake_sheet)
    steps = []

    areas = {"road": [AREA], "house": [AREA], "landmark": [AREA]}
    step1_extract.run(str(tmp_path), areas, lambda step, *_rest: steps.append(step))

    assert steps == [
        "scan_roads", "road_pieces", "road_sheet", "scan_houses", "house_pieces", "house_sheet",
        "scan_landmarks", "landmark_pieces", "landmark_sheet",
    ]


def test_contact_sheet_saves_each_piece_then_the_sheet_and_names_each_once_its_png_is_there(tmp_path):
    named = []

    def progress(_completed, _total, name):
        if name:
            assert (tmp_path / f"{name}.png").exists() and not (tmp_path / "_contact_sheet.png").exists()
            named.append(name)

    contact_sheet.render_contact_sheet(
        ["a", "b"], lambda name: (name, Image.new("RGBA", (16, 16), (200, 40, 40, 255))),
        str(tmp_path), str(tmp_path / "_contact_sheet.png"), progress,
    )

    assert named == ["a", "b"]
    assert (tmp_path / "_contact_sheet.png").exists()


def test_each_style_of_the_sample_world_has_its_own_buildings():
    world = World(DEFAULT_WORLD)
    found = {
        name: tuple(len(step1_extract._find_assets(world, [Area.between(*area) for area in areas[kind]], kind, lambda *_: None))
                    for kind in ("house", "landmark"))
        for name, areas in SAMPLE_STYLES.items()
    }
    assert found == {
        "thatched_village": (9, 3), "red_roof_town": (6, 1), "brick_old_town": (11, 10), "new_city": (10, 11),
        "medieval": (15, 4), "modern": (21, 21 + 3),   # with the stadium and the cranes
    }


def test_a_building_can_go_from_one_area_to_the_next_and_is_found_once():
    world = World(DEFAULT_WORLD)
    village = Area.between(*SAMPLE_STYLES["thatched_village"]["house"][0])
    cut = [Area(village.x0, -60, village.z0, village.z1), Area(-59, village.x1, village.z0, village.z1)]   # through a house
    steps = []

    def find(areas):
        return step1_extract._find_assets(world, areas, "house", lambda *step: steps.append(step))

    whole = find([village])
    assert find(cut) == find([village, *cut]) == whole
    assert len(find(cut[:1]) + find(cut[1:])) < len(whole)
    steps.clear()
    find([village, Area(-208, -17, -448, -321)])
    assert steps == sorted(steps) and steps[-1][1] == steps[-1][2]


def test_areas_that_are_apart_are_searched_apart():
    first, beside, apart = Area(0, 15, 0, 15), Area(16, 31, 0, 15), Area(48, 63, 0, 15)
    assert step1_extract._joined([first, apart, beside]) == [[apart], [first, beside]]
    assert step1_extract._joined([first, apart, Area(16, 47, 0, 15)]) == [[first, apart, Area(16, 47, 0, 15)]]
    assert step1_extract._joined([]) == []


def test_a_contact_sheet_leaves_as_few_gaps_as_it_can():
    grids = {1: (7, 1), 8: (8, 1), 10: (10, 1), 15: (8, 2), 18: (9, 2), 20: (10, 2), 21: (7, 3), 60: (10, 6)}
    assert {count: contact_sheet.sheet_grid(count) for count in grids} == grids


# --- build

def test_build_constructs_renders_then_exports_into_a_world_named_for_its_seed(monkeypatch, tmp_path):
    calls = []
    city = City(np.ones((1, 1, 1), np.int16), {"minecraft:air": 0, "minecraft:stone": 1}, 0, [])

    def fake_construct(seed, algo, data_version, step, planned, known):
        calls.append(("construct", seed, data_version))
        step(0)
        step(step2_build.CONSTRUCT_STEPS)
        return city

    def fake_write_world(built, out, **kwargs):
        assert built is city
        calls.append(("world", Path(out).name, kwargs["world_name"], kwargs["source_world"]))
        kwargs["progress"](1, 1)

    monkeypatch.setattr(step2_build, "construct", fake_construct)
    monkeypatch.setattr(step2_build, "source_data_version", lambda save: 4903)
    monkeypatch.setattr(step2_build, "city_render_path", lambda seed: str(tmp_path / f"seed_{seed}.png"))
    monkeypatch.setattr(step2_build, "write_world", fake_write_world)
    steps = []

    step2_build.run(12, ALGO, "source", lambda step, completed, total: steps.append((step, completed)))

    assert calls == [("construct", 12, 4903), ("world", "MC CityGen World 12", "MC CityGen World 12", "source")]
    assert (tmp_path / "seed_12.png").exists()
    assert steps[0] == ("construct", 0)
    assert [step for step, _completed in steps[-3:]] == ["render", "render", "world"]
