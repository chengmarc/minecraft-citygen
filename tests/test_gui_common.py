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
    def test_every_contact_sheet_has_to_be_there(self):
        with tempfile.TemporaryDirectory() as root:
            sheets = {name: os.path.join(root, f"{name}.png") for name in ("roads", "houses", "landmarks")}
            with mock.patch.object(files, "CONTACT_SHEETS", sheets):
                for sheet in sheets.values():
                    self.assertFalse(files.extracted_assets_ready())
                    open(sheet, "wb").close()
                self.assertTrue(files.extracted_assets_ready())
