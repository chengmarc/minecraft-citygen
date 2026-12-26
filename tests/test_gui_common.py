"""GUI file helpers: the shared artifact clearing.

``clear_pipeline_artifacts`` is used both on launch and when switching worlds, so
both paths get the same clean slate.
"""
import os
import tempfile
import unittest
from unittest import mock

from citygen.gui import files


class ClearPipelineArtifactsTests(unittest.TestCase):
    def test_wipes_pipeline_artifacts_but_keeps_saves_and_settings(self):
        with tempfile.TemporaryDirectory() as root:
            saves = os.path.join(root, "05_world", "saves")
            world = os.path.join(saves, "MC CityGen World 5")
            os.makedirs(world)
            open(os.path.join(world, "level.dat"), "wb").close()

            os.makedirs(os.path.join(root, "01_roads", "schem"))
            open(os.path.join(root, "01_roads", "schem", "a.schem"), "wb").close()
            open(os.path.join(root, "loose.png"), "wb").close()
            settings = os.path.join(root, "citygen.json")
            open(settings, "w").close()

            with (
                mock.patch.object(files, "APP_DATA", root),
                mock.patch.object(files, "SAVES", saves),
                mock.patch.object(files, "SETTINGS", settings),
            ):
                files.clear_pipeline_artifacts()

            self.assertTrue(os.path.exists(os.path.join(world, "level.dat")))  # saves kept
            self.assertFalse(os.path.exists(os.path.join(root, "01_roads")))   # pipeline wiped
            self.assertFalse(os.path.exists(os.path.join(root, "loose.png")))  # loose files wiped
            self.assertTrue(os.path.exists(settings))                           # settings kept


    def test_can_keep_the_extracted_pieces(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ("01_roads/schem/a.schem", "02_builds/buildings.json", "04_city/scene/pieces.png", "extraction.json"):
                path = os.path.join(root, *name.split("/"))
                os.makedirs(os.path.dirname(path), exist_ok=True)
                open(path, "wb").close()

            with (
                mock.patch.object(files, "APP_DATA", root),
                mock.patch.object(files, "SAVES", os.path.join(root, "05_world", "saves")),
                mock.patch.object(files, "SETTINGS", os.path.join(root, "citygen.json")),
                mock.patch.object(files, "ROADS_SCHEM", os.path.join(root, "01_roads", "schem")),
                mock.patch.object(files, "BUILDS_SCHEM", os.path.join(root, "02_builds", "schem")),
                mock.patch.object(files, "EXTRACTION_STAMP", os.path.join(root, "extraction.json")),
            ):
                files.clear_pipeline_artifacts(keep_extraction=True)

            self.assertEqual(sorted(os.listdir(root)), ["01_roads", "02_builds", "extraction.json"])


class ExtractedAssetsReadyTests(unittest.TestCase):
    def test_requires_only_road_and_build_contact_sheets(self):
        with tempfile.TemporaryDirectory() as root:
            road_sheet = os.path.join(root, "01_roads", "renders", "_contact_sheet.png")
            build_sheet = os.path.join(root, "02_builds", "renders", "_contact_sheet.png")
            os.makedirs(os.path.dirname(road_sheet))
            os.makedirs(os.path.dirname(build_sheet))

            with (
                mock.patch.object(files, "ROADS_CONTACT_SHEET", road_sheet),
                mock.patch.object(files, "BUILDS_CONTACT_SHEET", build_sheet),
            ):
                self.assertFalse(files.extracted_assets_ready())

                open(road_sheet, "wb").close()
                self.assertFalse(files.extracted_assets_ready())

                open(build_sheet, "wb").close()
                self.assertTrue(files.extracted_assets_ready())
