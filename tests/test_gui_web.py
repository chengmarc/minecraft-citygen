"""The GUI's Python side: what the page gets on load, how runs hand off to the pipeline, and what the server serves.

The bridge is plain Python, so these run without pywebview or a window.
"""

from __future__ import annotations

import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from citygen import step1_extract, step2_build
from citygen.errors import RunFailure
from citygen.tools import render_topdown
from citygen.gui import app as app_module
from citygen.gui import build_tab as build_tab_module
from citygen.gui import extract_tab as extract_module
from citygen.gui import files, server, worlds
from citygen.gui import form as form_module
from citygen.gui.bridge import Api
from citygen.gui.build_tab import BuildTab
from citygen.settings import ALGO, Area, CHUNK_SIZE, ROAD_SETS


NO_AREA = {"start": None, "end": None}   # as it was saved before 2.3.0
OWN_AREA = {"start": [0, 0, 0], "end": [15, 64, 15]}


class _ImmediateThread:
    def __init__(self, target, args=(), **_kwargs):
        self._target = target
        self._args = args

    def start(self):
        self._target(*self._args)


def _make_world(*parts):
    """A folder with what makes it a world, its level.dat unreadable: it goes by its folder's name."""
    world = Path(*parts)
    (world / "region").mkdir(parents=True)
    (world / "level.dat").write_bytes(b"")
    (world / "region" / "r.0.0.mca").write_bytes(b"")
    return str(world)


class _ApiTestCase(unittest.TestCase):
    """An :class:`Api` over in-memory settings, running jobs inline and recording its events."""

    saved_config = {}

    def setUp(self):
        self.saved = []
        self.events = []
        self.picked = None
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        patches = [
            mock.patch.object(extract_module, "EXTRACTION_STAMP", os.path.join(temp.name, "extraction.json")),
            mock.patch.object(files, "load_settings", return_value=dict(self.saved_config)),
            mock.patch.object(files, "save_settings", side_effect=lambda c: self.saved.append(dict(c))),
            mock.patch.object(files, "extracted_assets_ready", return_value=True),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.api = Api(
            lambda event, payload: self.events.append((event, payload)),
            pick_folder=lambda _initial: self.picked,
            thread_factory=_ImmediateThread,
        )

    def event_names(self):
        return [event for event, _payload in self.events]

    def last(self, event):
        return [payload for name, payload in self.events if name == event][-1]


class LaunchGatingTests(_ApiTestCase):
    def test_first_launch_requires_extracted_assets_before_a_build(self):
        with mock.patch.object(files, "extracted_assets_ready", return_value=False):
            gates = self.api.bootstrap()["gates"]

        self.assertEqual(gates, {"extract": True, "build": False})  # the bundled world and areas

    def test_a_city_size_saved_as_its_old_label_falls_back_to_the_default(self):
        values = form_module.form_values({"FINE": "Small", "GAP_MIXED": "3"})

        self.assertEqual(values["FINE"], str(ALGO.fine))
        self.assertEqual(values["GAP_MIXED"], "3")


class ExtractTests(_ApiTestCase):
    def test_extraction_run_passes_the_source_world_and_its_areas(self):
        calls = []

        def fake_run(save, areas, on_progress):
            calls.append((save, areas))
            on_progress("scan_roads", 1, 1)
            on_progress("landmark_sheet", 1, 1)

        with mock.patch.object(step1_extract, "run", side_effect=fake_run):
            self.assertEqual(self.api.run_extract(), {})

        save, areas = calls[0]
        self.assertEqual(save, extract_module.default_extraction()["world_path"])
        self.assertEqual(areas, {
            "road": "modern",
            "house": [Area(-208, -17, -448, -321), Area(-272, -17, -304, -177)],
            "landmark": [Area(16, 335, -448, -321), Area(16, 303, -304, -177), Area(16, 207, 16, 127)],
        })

    def test_each_rendered_piece_is_shown_as_it_lands(self):
        with tempfile.TemporaryDirectory() as renders:
            def fake_run(_save, _areas, on_progress):
                Path(renders, "07_small_1x1_I.png").write_bytes(b"png")
                on_progress("road_sheet", 1, 3, "07_small_1x1_I")
                on_progress("road_sheet", 3, 3)

            with (
                mock.patch.object(extract_module, "ROADS_RENDERS", renders),
                mock.patch.object(step1_extract, "run", side_effect=fake_run),
            ):
                self.api.run_extract()

        pieces = [payload for event, payload in self.events if event == "piece"]
        self.assertEqual([(p["viewer"], p["index"], p["sheet"]) for p in pieces], [("roads", 1, (7, 1))])

    def api_with(self, **extraction):
        """An :class:`Api` whose saved extraction is a fresh install's but for ``extraction``; None leaves a key out."""
        state = {**extract_module.default_extraction(), **extraction}
        state = {key: value for key, value in state.items() if value is not None}
        with mock.patch.object(files, "load_settings", return_value={"extraction": state}):
            return Api(lambda *_: None, pick_folder=lambda _: None, thread_factory=_ImmediateThread)

    def extracted_areas(self, api):
        with mock.patch.object(step1_extract, "run") as run:
            self.assertEqual(api.run_extract(), {})
        return run.call_args.args[1]

    def test_extract_needs_an_area_of_houses_or_of_landmarks(self):
        for key, other in (("house", "landmark"), ("landmark", "house")):
            api = self.api_with(**{key: NO_AREA})
            self.assertTrue(api.bootstrap()["gates"]["extract"])
            areas = self.extracted_areas(api)
            self.assertEqual(areas[key], [])
            self.assertTrue(areas[other])

        api = self.api_with(house=NO_AREA, landmark=NO_AREA)
        self.assertFalse(api.bootstrap()["gates"]["extract"])
        self.assertEqual(api.run_extract()["error"]["code"], "areas_missing")

    def test_the_roads_are_a_set_that_comes_with_the_app_or_the_road_area(self):
        self.assertEqual(self.api.set_roads("medieval")["extraction"]["roads"], "medieval")
        self.assertEqual(self.extracted_areas(self.api)["road"], "medieval")

        self.assertEqual(self.api.set_areas("road", [OWN_AREA])["extraction"]["roads"], "own")
        self.assertEqual(self.extracted_areas(self.api)["road"], [Area(0, 15, 0, 15)])

        self.assertEqual(self.api.set_roads("modern")["extraction"]["roads"], "modern")
        self.assertEqual(self.extracted_areas(self.api)["road"], "modern")
        self.assertEqual(self.api.chosen_areas("road"), [OWN_AREA])   # kept, to go back to

    def test_roads_saved_before_there_was_a_choice(self):
        """Before 2.3.0 there was only a road area, and the sample world's two sets were areas like any other."""
        def roads(**saved):
            return self.api_with(roads=None, **saved).bootstrap()["extraction"]["roads"]

        modern, medieval = ({"start": list(start), "end": list(end)} for start, end in ROAD_SETS.values())
        own = {"start": [0, 0, 0], "end": [15, 64, 15]}
        self.assertEqual(roads(road=modern), "modern")
        self.assertEqual(roads(road=medieval), "medieval")
        self.assertEqual(roads(road=own), "own")
        self.assertEqual(roads(road=modern, world_path="C:/mc/mine"), "own")
        self.assertEqual(roads(road=NO_AREA, world_path="C:/mc/mine"), "modern")

    def test_areas_saved_on_the_old_sample_world_go_back_to_its_own(self):
        """2.3.0 moved the sample world's buildings. Areas of another world, or chosen since, stay."""
        old = {"start": [-384, 64, -192], "end": [-17, 65, -17]}
        default = extract_module.default_extraction()

        def house(**saved):
            return self.api_with(house=old, **saved).chosen_areas("house")

        self.assertEqual(house(roads=None, road=NO_AREA), default["house"])
        self.assertEqual(house(roads=None, road=NO_AREA, world_path="C:/mc/mine"), [old])
        self.assertEqual(house(roads="modern"), [old])

    def test_a_new_world_keeps_the_apps_roads_but_not_ones_own(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(files, "clear_pipeline_artifacts"):
            self.api.set_roads("medieval")
            answer = self.api.choose_world(_make_world(folder, "A"))
            self.assertEqual(answer["extraction"]["roads"], "medieval")

            self.api.set_areas("road", [OWN_AREA])
            answer = self.api.choose_world(_make_world(folder, "B"))
            self.assertEqual(answer["extraction"]["roads"], "modern")
            self.assertEqual(self.saved[-1]["extraction"]["road"], [])

    def test_picking_a_folder_without_region_files_warns_and_changes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            self.picked = folder
            answer = self.api.browse_world()

        self.assertEqual(answer["warning"], {"code": "not_a_world", "detail": folder})
        self.assertEqual(self.saved, [])

    def test_picking_a_new_world_clears_the_areas_and_the_pipeline_artifacts(self):
        self.picked = "C:/mc/new-world"
        with (
            mock.patch.object(extract_module, "has_region_files", return_value=True),
            mock.patch.object(files, "clear_pipeline_artifacts") as clear,
        ):
            answer = self.api.browse_world()

        clear.assert_called_once()
        self.assertTrue(answer["changed"])
        self.assertEqual(answer["extraction"]["worldPath"], "C:/mc/new-world")
        self.assertFalse(any(answer["extraction"]["areas"].values()))
        self.assertFalse(answer["gates"]["extract"])

    def test_default_brings_back_the_bundled_world_and_its_areas(self):
        self.picked = "C:/mc/new-world"
        with (
            mock.patch.object(extract_module, "has_region_files", return_value=True),
            mock.patch.object(files, "clear_pipeline_artifacts") as clear,
        ):
            self.api.browse_world()
            answer = self.api.choose_world(extract_module.DEFAULT_WORLD)

        default = extract_module.default_extraction()
        self.assertTrue(answer["changed"])
        self.assertEqual(answer["extraction"]["worldPath"], default["world_path"])
        self.assertTrue(all(answer["extraction"]["areas"].values()))
        self.assertEqual(clear.call_count, 2)   # the browse, then the default

    def test_cancelling_the_folder_picker_changes_nothing(self):
        answer = self.api.browse_world()

        self.assertNotIn("changed", answer)
        self.assertEqual(self.saved, [])

    def test_choosing_the_sample_world_brings_its_areas(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(files, "clear_pipeline_artifacts"):
            self.assertFalse(self.api.choose_world(_make_world(folder, "A"))["gates"]["extract"])
            answer = self.api.choose_world(extract_module.DEFAULT_WORLD)

        self.assertTrue(answer["changed"])
        self.assertTrue(answer["gates"]["extract"])

    def test_choosing_the_sample_world_again_brings_back_the_areas_that_were_moved(self):
        self.api.set_areas("house", [OWN_AREA])
        with mock.patch.object(files, "clear_pipeline_artifacts") as clear:
            answer = self.api.choose_world(extract_module.DEFAULT_WORLD)

        clear.assert_called_once()
        self.assertTrue(answer["changed"])
        self.assertEqual(self.saved[-1]["extraction"], extract_module.default_extraction())

    def test_choosing_the_world_in_use_keeps_its_areas_and_pieces(self):
        world = extract_module.default_extraction()["world_path"]
        with mock.patch.object(files, "clear_pipeline_artifacts") as clear:
            answer = self.api.choose_world(world + os.sep)

        clear.assert_not_called()
        self.assertNotIn("changed", answer)
        self.assertTrue(answer["gates"]["extract"])

    def test_the_picker_finds_the_world_from_a_folder_above_or_inside_it(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(files, "clear_pipeline_artifacts"):
            one = _make_world(folder, "one", "minecraft", "saves", "A")
            for picked in (os.path.join(folder, "one"), one, os.path.join(one, "region")):
                self.api.choose_world(extract_module.DEFAULT_WORLD)
                self.picked = picked
                self.assertEqual(self.api.browse_world()["extraction"]["worldPath"], one)

            _make_world(folder, "two", "saves", "B")
            self.picked = folder
            answer = self.api.browse_world()

        self.assertNotIn("changed", answer)
        self.assertEqual(sorted(os.path.basename(world["path"]) for world in answer["worlds"]), ["A", "B"])

    def test_the_search_finds_worlds_by_how_they_are_kept_and_remembers_where(self):
        with tempfile.TemporaryDirectory() as folder:
            _make_world(folder, "any launcher", "x", "saves", "A")
            _make_world(folder, "ours", "saves", "B")
            _make_world(folder, "not in saves", "C")
            Path(folder, "empty", "saves", "D").mkdir(parents=True)
            with (
                mock.patch.object(worlds, "search_starts", return_value=[folder, folder]),
                mock.patch.object(worlds, "skipped_folders", return_value=[os.path.join(folder, "ours")]),
            ):
                self.api.find_worlds(1)
                self.api.find_worlds(2)   # from what's remembered, and once

        for search in (1, 2):
            sent = [payload for name, payload in self.events if name == "worlds" and payload["search"] == search]
            self.assertEqual([[w["name"] for w in payload.get("worlds", [])] for payload in sent], [[], ["A"], []])
            self.assertIn("sample", sent[0])
            self.assertTrue(sent[-1]["done"])
        self.assertEqual(self.saved[-1]["worlds"], {"saves": [os.path.join(folder, "any launcher", "x", "saves")]})

    def test_a_stopped_search_ends(self):
        self.assertEqual(list(worlds.find_saves([tempfile.gettempdir()], stopped=lambda: True)), [])

    def test_region_map_opens_on_the_default_area_when_none_is_saved(self):
        state = extract_module.default_extraction()
        state["landmark"] = {"start": None, "end": None}
        with mock.patch.object(files, "load_settings", return_value={"extraction": state}):
            api = Api(lambda *_: None, pick_folder=lambda _: None, thread_factory=_ImmediateThread)

        default = extract_module.default_extraction()["landmark"]
        self.assertEqual(api.chosen_areas("landmark"), default)

    def test_region_map_opens_with_no_area_on_a_world_of_ones_own(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(files, "clear_pipeline_artifacts"):
            self.api.choose_world(_make_world(folder, "A"))
            self.assertEqual(self.api.chosen_areas("landmark"), [])

    def test_each_kind_can_have_several_areas_or_none(self):
        other = {"start": [64, 0, 64], "end": [79, 0, 79]}
        self.assertTrue(self.api.set_areas("house", [OWN_AREA, other])["extraction"]["areas"]["house"])
        self.assertEqual(self.api.chosen_areas("house"), [OWN_AREA, other])
        self.assertEqual(self.extracted_areas(self.api)["house"], [Area(0, 15, 0, 15), Area(64, 79, 64, 79)])

        answer = self.api.set_areas("house", [])
        self.assertFalse(answer["extraction"]["areas"]["house"])
        self.assertTrue(answer["gates"]["extract"])   # there are still the landmarks
        self.assertFalse(self.api.set_areas("landmark", [])["gates"]["extract"])

    def test_the_map_so_far_says_how_far_down_it_is_drawn(self):
        meta = {"x0": 0, "x1": 63, "z0": 0, "z1": 63, "step": 1}

        def fake_cached(save_path, cache_dir, *, on_progress, on_partial):
            on_progress(1, 4)
            on_partial(Path("partial.png"), meta)
            return Path("map.png"), meta

        with (
            mock.patch.object(render_topdown, "cached_topdown_preview", side_effect=fake_cached),
            mock.patch.object(extract_module, "image", return_value={"src": "/files/x.png?v=1"}),
        ):
            self.api.load_world_map()

        partial = [payload for event, payload in self.events if event == "worldMap" and payload.get("partial")]
        self.assertEqual(partial[0]["drawn"], 0.25)

    def test_extract_progress_drops_reports_that_would_not_move_the_bar_but_keeps_each_end(self):
        reports = []
        report = extract_module.coalesce(lambda *args: reports.append(args))
        for done in range(1001):
            report("scan_houses", done, 1000)

        self.assertEqual(len(reports), extract_module.PROGRESS_BUCKETS + 1)
        self.assertEqual(reports[-1], ("scan_houses", 1000, 1000))


class KeptExtractionTests(unittest.TestCase):
    """The pieces an extraction made are kept at the next launch only while extracting again would make the same."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.region = self.root / "world" / "region" / "r.0.0.mca"
        self.region.parent.mkdir(parents=True)
        self.region.write_bytes(b"as extracted")
        self.saved = {**extract_module.default_extraction(), "world_path": str(self.root / "world")}
        for patch in (
            mock.patch.object(extract_module, "EXTRACTION_STAMP", str(self.root / "extraction.json")),
            mock.patch.object(files, "extracted_assets_ready", return_value=True),
            mock.patch.object(files, "load_settings", side_effect=lambda: {"extraction": self.saved}),
            mock.patch.object(files, "save_settings"),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def extract(self, **run):
        api = Api(lambda *_: None, pick_folder=lambda _: None, thread_factory=_ImmediateThread)
        with mock.patch.object(step1_extract, "run", **run):
            self.assertEqual(api.run_extract(), {})

    def test_the_same_world_and_areas_keep_them(self):
        self.assertFalse(extract_module.extraction_is_current())   # nothing extracted yet
        self.extract()
        self.assertTrue(extract_module.extraction_is_current())

    def test_a_world_built_in_since_doesnt(self):
        self.extract()
        self.region.write_bytes(b"one more house")
        self.assertFalse(extract_module.extraction_is_current())

    def test_another_area_doesnt(self):
        self.extract()
        self.saved = {**self.saved, "house": {"start": [0, 0, 0], "end": [15, 64, 15]}}
        self.assertFalse(extract_module.extraction_is_current())

    def test_other_roads_dont(self):
        self.extract()
        self.saved = {**self.saved, "roads": "medieval"}
        self.assertFalse(extract_module.extraction_is_current())

    def test_an_extraction_that_failed_doesnt(self):
        self.extract()
        self.extract(side_effect=RuntimeError("disk full"))
        self.assertFalse(extract_module.extraction_is_current())


class ShowCityTests(_ApiTestCase):
    def show(self, state, fresh=False, **plan):
        """``show_city``'s answer, and the seeds and settings it planned, with the plan's own work stubbed out."""
        planned = []
        with (
            mock.patch.object(step2_build, "plan", **(plan or {"side_effect": lambda *args: planned.append(args) or ()})),
            mock.patch.object(BuildTab, "_send_scene") as send,
        ):
            answer = self.api.show_city(state, fresh)
        return answer, planned, send

    def test_it_shows_the_city_of_the_seed_and_settings_there_are(self):
        answer, planned, send = self.show({**form_module.default_state(), "seed": "9"})

        self.assertEqual(answer["state"]["seed"], "9")
        self.assertEqual(planned, [(9, ALGO)])
        send.assert_called_once_with(9, (), building=False)
        self.assertEqual(self.saved[-1]["algo"]["seed"], "9")

    def test_a_new_city_is_a_new_seed(self):
        answer, planned, _send = self.show({**form_module.default_state(), "seed": "9"}, fresh=True)

        self.assertNotEqual(answer["state"]["seed"], "9")
        self.assertEqual(planned[0][0], int(answer["state"]["seed"]))

    def test_a_missing_seed_gets_one(self):
        answer, planned, _send = self.show({**form_module.default_state(), "seed": ""})

        self.assertEqual(planned, [(int(answer["state"]["seed"]), ALGO)])

    def test_invalid_config_returns_the_error_without_planning(self):
        state = form_module.default_state()
        state["algo"]["GAP_BIG"] = "lots"
        answer, planned, _send = self.show(state)

        self.assertEqual(answer["error"], {"code": "invalid_config", "detail": "GAP_BIG"})
        self.assertEqual((planned, self.events), ([], []))

    def test_a_city_that_cant_be_shown_is_reported(self):
        self.show({**form_module.default_state(), "seed": "9"}, side_effect=RuntimeError("no roads"))

        self.assertEqual(self.event_names(), ["failed"])
        self.assertEqual(self.last("failed")["detail"], "no roads")

    def test_only_the_last_city_asked_for_is_worked_out(self):
        waiting = []

        class Later:
            def __init__(self, target, daemon):
                self.start = lambda: waiting.append(target)

        api = Api(lambda *_: None, pick_folder=lambda _: None, thread_factory=Later)
        state = form_module.default_state()
        with mock.patch.object(step2_build, "plan", return_value=()) as plan, mock.patch.object(BuildTab, "_send_scene"):
            for seed in ("1", "2", "3"):
                api.show_city({**state, "seed": seed}, False)
            for run in waiting:
                run()

        plan.assert_called_once_with(3, ALGO)


class BuildTests(_ApiTestCase):
    saved_config = {"extraction": {**extract_module.default_extraction(), "world_path": "C:/mc/source-world"}}

    def test_build_run_exports_city_using_the_selected_source_world(self):
        calls = []

        def fake_build(seed, algo, save, on_progress, planned, known):
            calls.append((seed, algo, save))
            on_progress("construct", 5, 8)
            on_progress("world", 1, 1)

        state = {**form_module.default_state(), "seed": "9"}
        with mock.patch.object(step2_build, "run", side_effect=fake_build):
            self.assertEqual(self.api.run_build(state), {})

        self.assertEqual(calls, [(9, ALGO, "C:/mc/source-world")])
        reports = [payload for event, payload in self.events if event == "progress"]
        self.assertEqual(reports[0], {"tab": "build"})
        self.assertEqual(
            reports[1], {"tab": "build", "step": "construct", "completed": 5, "total": 8, "detail": None},
        )
        self.assertEqual(self.event_names()[-2:], ["done", "finished"])


    def test_a_build_goes_on_from_the_plan_of_the_city_on_show(self):
        state = {**form_module.default_state(), "seed": "9"}
        with (
            mock.patch.object(step2_build, "plan", return_value=("the", "plan")),
            mock.patch.object(BuildTab, "_send_scene"),
            mock.patch.object(step2_build, "run") as run,
        ):
            self.api.show_city(state, False)
            self.api.run_build(state)
            self.api.run_build({**state, "seed": "10"})   # another city: not that plan

        self.assertEqual([call.kwargs["known"] for call in run.call_args_list], [("the", "plan"), None])

    def test_the_built_world_is_shown_when_the_page_asks(self):
        with mock.patch.object(step2_build, "run"):
            self.api.run_build({**form_module.default_state(), "seed": "9"})
        with mock.patch.object(files, "show_in_file_manager") as show:
            self.assertEqual(self.api.show_world(), {})

        self.assertEqual(Path(show.call_args.args[0]).name, "MC CityGen World 9")

    def test_a_world_that_isnt_there_is_an_error_not_another_folder(self):
        with mock.patch.object(files.subprocess, "Popen") as popen:
            self.assertEqual(self.api.show_world()["error"]["code"], "worlds_folder")

        popen.assert_not_called()


class BuildSceneTests(_ApiTestCase):
    def build(self, **patches):
        """A build that gets as far as its plan, with the scene's own work stubbed out."""
        def fake_build(seed, algo, save, on_progress, planned, known):
            planned("network", "placements", "catalog", "road pieces")

        with (
            tempfile.TemporaryDirectory() as folder,
            mock.patch.object(step2_build, "run", side_effect=fake_build),
            mock.patch.multiple(
                build_tab_module, CITY_SCENE=folder, BUILD_CATALOG=__file__,
                city_scene_path=lambda seed: os.path.join(folder, f"seed_{seed}.json"),
                file_url=lambda path: f"/files/{os.path.basename(path)}",
                piece_pictures=mock.Mock(), pack=mock.Mock(return_value=(mock.Mock(), {})),
                **{"plan_scene": mock.Mock(return_value={"items": []}), **patches},
            ),
        ):
            self.api.run_build({**form_module.default_state(), "seed": "9"})

    def test_the_city_goes_up_from_the_builds_own_plan(self):
        plan_scene = mock.Mock(return_value={"items": []})
        self.build(plan_scene=plan_scene)

        plan_scene.assert_called_once_with(9, "network", "placements", "catalog", "road pieces", {})
        self.assertEqual(self.last("scene"), {
            "plan": "/files/seed_9.json", "sheet": "/files/pieces.png", "building": True,
        })

    def test_a_build_goes_on_without_it(self):
        with mock.patch("traceback.print_exc"):
            self.build(plan_scene=mock.Mock(side_effect=RuntimeError("no scene")))

        self.assertNotIn("scene", self.event_names())
        self.assertEqual(self.event_names()[-2:], ["done", "finished"])


class WarmUpTests(unittest.TestCase):
    def test_launch_warms_up_the_isometric_renderer(self):
        # The warm-up swallows every error, so a stale import would only show as a slow first extraction.
        with mock.patch("citygen.tools.render_isometric.warm_up") as warm_up:
            app_module._warm_up_renderer()

        warm_up.assert_called_once()


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "previews").mkdir()
        (self.root / "previews" / "seed 1.png").write_bytes(b"\x89PNG")
        (self.root.parent / f"{self.root.name}-secret.txt").write_text("no")
        self.addCleanup((self.root.parent / f"{self.root.name}-secret.txt").unlink)
        patches = [
            mock.patch.object(server, "APP_DATA", str(self.root)),
            mock.patch.dict(server.ROUTES, {"/files/": self.root}),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def get(self, path):
        status = []
        body = server.app({"PATH_INFO": path, "REQUEST_METHOD": "GET", "wsgi.input": io.BytesIO()},
                          lambda s, headers: status.append((s, dict(headers))))
        return status[0][0], status[0][1], b"".join(body)

    def test_file_url_names_the_file_and_its_version(self):
        url = server.file_url(self.root / "previews" / "seed 1.png")

        self.assertTrue(url.startswith("/files/previews/seed%201.png?v="))
        self.assertEqual(self.get(url.split("?")[0])[2], b"\x89PNG")

    def test_file_url_is_none_for_a_missing_file_or_one_outside_appdata(self):
        self.assertIsNone(server.file_url(self.root / "previews" / "missing.png"))
        self.assertIsNone(server.file_url(self.root.parent / f"{self.root.name}-secret.txt"))

    def test_nothing_outside_a_route_is_served(self):
        status, _headers, _body = self.get(f"/files/../{self.root.name}-secret.txt")

        self.assertEqual(status, "404 Not Found")

    def test_the_page_is_served_with_its_content_types(self):
        for path, content_type in (
            ("/", "text/html"), ("/app.js", "text/javascript"), ("/app.css", "text/css"), ("/icons/extract.svg", "image/svg+xml"),
            ("/i18n/en.json", "application/json"),
        ):
            with self.subTest(path=path):
                status, headers, _body = self.get(path)
                self.assertEqual((status, headers["Content-Type"]), ("200 OK", content_type))


class WorldPreviewTests(unittest.TestCase):
    def test_each_picture_so_far_is_its_own_file_and_a_new_render_clears_the_last(self):
        from PIL import Image

        meta = {"x0": 0, "x1": 15, "z0": 0, "z1": 15, "step": 1}

        def render(cache, mtime, pictures):
            def fake_render(save_path, *, on_progress=None, on_partial=None):
                for _ in range(pictures):
                    on_partial(Image.new("RGB", (16, 16)), meta)
                return Image.new("RGB", (16, 16)), meta

            reported = []
            with (
                mock.patch.object(render_topdown, "render_topdown_preview", side_effect=fake_render),
                mock.patch.object(render_topdown, "_preview_region_mtime", return_value=mtime),
            ):
                png, _meta = render_topdown.cached_topdown_preview(
                    "C:/mc/world", cache, on_partial=lambda p, m: reported.append(p),
                )
            return png, reported

        with tempfile.TemporaryDirectory() as cache:
            png, first = render(cache, 1.0, pictures=2)
            self.assertEqual(len(set(first)), 2)                      # two pictures, two files
            self.assertTrue(all(path.exists() for path in first))     # kept, for a page still fetching them
            self.assertTrue(png.exists())

            _png, second = render(cache, 2.0, pictures=1)             # the world changed: drawn again
            self.assertEqual(second, first[:1])
            self.assertFalse(first[1].exists())                       # the last render's other picture is gone


class PageMirrorTests(unittest.TestCase):
    """What Python and the page each hold a copy of, kept in step."""

    def read(self, name):
        return (server.STATIC / name).read_text(encoding="utf-8")

    def test_the_language_files_word_every_code_python_sends(self):
        form = _language("en")["form"]
        self.assertEqual(set(form["knobs"]), set(form_module.KNOBS))
        self.assertEqual(set(form["groups"]), set(form_module.GROUPS))
        for name, options in form_module.SELECTOR_OPTIONS.items():
            self.assertEqual(sorted(form["options"][name]), sorted(options), name)

    def test_the_language_files_word_every_error_python_sends(self):
        text = _language("en")
        source = "\n".join(path.read_text(encoding="utf-8") for path in Path(server.__file__).parents[1].rglob("*.py"))
        answered = set(re.findall(r'"code": "(\w+)"', source))
        failures = set(re.findall(r'RunFailure\(\s*"(\w+)"', source))

        self.assertEqual(answered - {"running"}, set(text["errors"]) - {"unknown"})
        self.assertEqual(failures, set(text["failures"]))

    def test_the_page_loads_every_script_and_stylesheet_it_has(self):
        page = self.read("index.html")
        linked = re.findall(r'<(?:script src|link rel="stylesheet" href)="([^"]+)"', page)
        present = sorted(
            path.relative_to(server.STATIC).as_posix() for path in server.STATIC.rglob("*") if path.suffix in (".js", ".css")
        )
        shared = sorted(
            f"/shared/{path.relative_to(server.SHARED).as_posix()}" for path in server.SHARED.rglob("*") if path.suffix in (".js", ".css")
        )
        self.assertEqual(sorted(linked), sorted(present + shared))

    def test_construction_has_a_weight_per_step(self):
        # A build's shares of the bar are percents of its time, so they add up to 100.
        weights = re.search(r"const CONSTRUCT_WEIGHTS = \[([^\]]*)\];", self.read("progress/steps.js")).group(1)
        self.assertEqual(len(weights.split(",")), step2_build.CONSTRUCT_STEPS)
        rest = re.search(r"render: (\d+), world: (\d+),", self.read("progress/steps.js")).groups()
        self.assertEqual(sum(map(int, [*weights.split(","), *rest])), 100)

    def test_the_language_files_word_what_every_extraction_step_does(self):
        details = re.search(r"const EXTRACT_DETAILS = \{([^}]*)\};", self.read("progress/steps.js")).group(1)
        weights = re.search(r"weights: \{([^}]*scan_roads[^}]*)\}", self.read("progress/steps.js")).group(1)
        first = {step: int(at) for step, at in re.findall(r"(\w+): (\d+)", details)}

        self.assertEqual(list(first), re.findall(r"(\w+):", weights))
        used = [at + more for step, at in first.items() for more in range(2 if step.endswith("_sheet") else 1)]
        self.assertEqual(used, list(range(len(_language("en")["stepDetails"]["extract"]))))

    def test_the_language_files_word_every_construction_step(self):
        self.assertEqual(len(_language("en")["stepDetails"]["build"]["construct"]), step2_build.CONSTRUCT_STEPS)

    def test_the_region_map_snaps_to_the_same_chunks(self):
        self.assertIn(f"const CHUNK_SIZE = {CHUNK_SIZE};", self.read("region/region.js"))

    def test_the_window_reads_its_colours_from_the_page(self):
        for color in app_module.page_colors("app-bg", "sky", "sky-text"):
            self.assertRegex(color, r"^#[0-9a-fA-F]{6}$")


def _language(code):
    return json.loads((server.STATIC / "i18n" / f"{code}.json").read_text(encoding="utf-8"))


def _strings(words, path=""):
    """Every string in a language file, by its dotted path."""
    if isinstance(words, str):
        yield path, words
        return
    items = words.items() if isinstance(words, dict) else enumerate(words)
    for key, value in items:
        yield from _strings(value, f"{path}.{key}" if path else str(key))


def _word(words, key):
    for part in key.split("."):
        words = words[part]
    return words


class LanguageTests(_ApiTestCase):
    def codes(self):
        return sorted(path.stem for path in (server.STATIC / "i18n").glob("*.json"))

    def test_the_page_lists_every_language_it_has(self):
        listed = re.search(r"const LANGUAGES = \{(.*?)\};", (server.STATIC / "text.js").read_text(encoding="utf-8"), re.S)

        self.assertEqual(sorted(re.findall(r"^\s*(\w+):", listed.group(1), re.M)), self.codes())

    def test_every_language_has_the_same_words_and_placeholders_as_english(self):
        english = dict(_strings(_language("en")))
        for code in self.codes():
            with self.subTest(code=code):
                words = dict(_strings(_language(code)))
                self.assertEqual(set(words), set(english))
                for path, text in english.items():
                    self.assertEqual(
                        sorted(re.findall(r"\{\w+\}", words[path])), sorted(re.findall(r"\{\w+\}", text)), path,
                    )
                    self.assertTrue(words[path].strip(), path)

    def test_the_translations_are_translated(self):
        english = dict(_strings(_language("en")))
        borrowed = {
            "autoVersion", "form.options.GAP_MIXED.4", "page.ok",
            "segments.build.schematic", "page.roads.modern",
        }
        for code in set(self.codes()) - {"en"}:
            words = dict(_strings(_language(code)))
            self.assertEqual({path for path, text in english.items() if words[path] == text} - borrowed, set(), code)

    def test_every_word_the_page_names_exists(self):
        page = (server.STATIC / "index.html").read_text(encoding="utf-8")
        keys = re.findall(r'data-(?:text(?:-title|-placeholder|-label)?|message)="([^"]+)"', page)

        self.assertGreater(len(keys), 30)
        for code in self.codes():
            for key in keys:
                self.assertIsInstance(_word(_language(code), key), str, f"{code}: {key}")

    def test_the_page_keeps_no_words_of_its_own(self):
        page = (server.STATIC / "index.html").read_text(encoding="utf-8")
        body = re.sub(r"<!--.*?-->|<script.*?</script>", "", page[page.index("<body"):], flags=re.S)

        self.assertEqual(re.findall(r'\s(?:title|placeholder|aria-label)="(?!-")', body), [])   # "-" has no language
        words = re.findall(r">\s*([^<>]*[^\W\d_][^<>]*?)\s*<", body)
        self.assertEqual(sorted(set(words)), ["MC CityGen", "Shift"])

    def test_no_language_until_one_is_chosen_then_the_chosen_one(self):
        self.assertIsNone(self.api.bootstrap()["language"])

        answer = self.api.set_language("de")

        self.assertIn("extraction", answer)
        self.assertEqual(self.saved[-1]["language"], {"code": "de"})

    def test_a_chosen_language_comes_back_on_load(self):
        with mock.patch.object(files, "load_settings", return_value={"language": {"code": "ja"}}):
            api = Api(lambda *_: None, pick_folder=lambda _: None, thread_factory=_ImmediateThread)

        self.assertEqual(api.bootstrap()["language"], "ja")

    def test_a_failure_the_page_can_word_sends_its_code(self):
        failure = RunFailure("no_road_pieces", "no roads")
        with mock.patch.object(step1_extract, "run", side_effect=failure):
            self.api.run_extract()

        self.assertEqual(self.last("failed"), {"tab": "extract", "code": "no_road_pieces", "detail": "no roads"})

    def test_a_failure_that_names_something_sends_it(self):
        failure = RunFailure("missing_road_pieces", "missing: 03, 18", "03, 18")
        with mock.patch.object(step1_extract, "run", side_effect=failure):
            self.api.run_extract()

        self.assertEqual(self.last("failed")["detail"], "03, 18")
