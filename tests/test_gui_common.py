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
    def clear(self, **options):
        """What's left at the top of an appdata/ with a bit of everything in it, after clearing it."""
        with tempfile.TemporaryDirectory() as root:
            for name in ("extract/roads/schem/a.schem", "build/scene/pieces.png", "worlds/MC CityGen World 5/level.dat",
                         "05_world/saves/MC CityGen World 4/level.dat", "02_builds/buildings.json", "citygen.json", "loose.png"):
                path = os.path.join(root, *name.split("/"))
                os.makedirs(os.path.dirname(path), exist_ok=True)
                open(path, "wb").close()

            with (
                mock.patch.object(files, "APP_DATA", root),
                mock.patch.object(files, "SAVES", os.path.join(root, "worlds")),
                mock.patch.object(files, "LEGACY_SAVES", os.path.join(root, "05_world")),
                mock.patch.object(files, "SETTINGS", os.path.join(root, "citygen.json")),
                mock.patch.object(files, "EXTRACTED", os.path.join(root, "extract")),
            ):
                files.clear_pipeline_artifacts(**options)

            self.assertTrue(os.path.exists(os.path.join(root, "worlds", "MC CityGen World 5", "level.dat")))
            self.assertTrue(os.path.exists(os.path.join(root, "05_world", "saves", "MC CityGen World 4", "level.dat")))
            return sorted(os.listdir(root))

    def test_wipes_pipeline_artifacts_but_keeps_worlds_and_settings(self):
        self.assertEqual(self.clear(), ["05_world", "citygen.json", "worlds"])

    def test_can_keep_the_extracted_pieces(self):
        self.assertEqual(self.clear(keep_extraction=True), ["05_world", "citygen.json", "extract", "worlds"])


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
