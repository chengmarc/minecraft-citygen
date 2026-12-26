"""Paths: where the app keeps its data."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from citygen import paths


# --- frozen app data root -------------------------------------------------

class CheckoutRootTests(unittest.TestCase):
    def test_a_checkout_keeps_its_data_at_the_repo_root_not_beside_the_entry_script(self):
        with tempfile.TemporaryDirectory() as repo:
            src = Path(repo) / "src"
            (src / "citygen").mkdir(parents=True)
            (src / "citygen" / "application.pyw").touch()
            (Path(repo) / "pyproject.toml").touch()

            root = paths._repo_checkout_root(str(src))

        self.assertEqual(Path(root), Path(repo).resolve())


class FrozenAppRootTests(unittest.TestCase):
    def test_packaged_app_writes_to_the_real_package_folder(self):
        local = str(Path.home() / "AppData" / "Local")
        with mock.patch.object(paths, "_package_family_name", return_value="CityGen_abc123"), \
                mock.patch.dict(os.environ, {"LOCALAPPDATA": local}):
            root = paths._frozen_app_root()
        expected = Path(local) / "Packages" / "CityGen_abc123" / "LocalCache" / "Local" / "MC CityGen"
        self.assertEqual(root, os.path.normpath(expected))

    def test_unwritable_exe_dir_falls_back_to_user_data_root(self):
        with mock.patch.object(paths, "_package_family_name", return_value=""), \
                mock.patch.object(paths, "_is_writable_dir", return_value=False):
            self.assertEqual(paths._frozen_app_root(), paths._user_data_root())

    def test_is_writable_dir_probes_with_a_real_file(self):
        with tempfile.TemporaryDirectory() as tempdir:
            self.assertTrue(paths._is_writable_dir(Path(tempdir)))
            self.assertEqual(os.listdir(tempdir), [])  # the probe cleans up after itself
            self.assertFalse(paths._is_writable_dir(Path(tempdir) / "missing"))


# --- legacy data migration ---------------------------------------------------

class LegacyDataMigrationTests(unittest.TestCase):
    def _legacy_root(self, root: Path) -> None:
        (root / "artifacts" / "05_world" / "saves" / "World 5").mkdir(parents=True)
        (root / "src" / "config").mkdir(parents=True)
        (root / "src" / "config" / "citygen.json").write_text("{}", encoding="utf-8")

    def test_moves_artifacts_and_settings_into_appdata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._legacy_root(root)

            paths._migrate_legacy_data(root, installed=True)

            self.assertTrue((root / "appdata" / "worlds" / "World 5").is_dir())
            self.assertFalse((root / "appdata" / "05_world").exists())
            self.assertTrue((root / "appdata" / "citygen.json").is_file())
            self.assertFalse((root / "artifacts").exists())
            self.assertFalse((root / "src").exists())  # an installed copy's src/ held only the settings

    def test_keeps_src_in_a_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._legacy_root(root)

            paths._migrate_legacy_data(root, installed=False)

            self.assertTrue((root / "appdata" / "citygen.json").is_file())
            self.assertTrue((root / "src" / "config").is_dir())

    def test_leaves_existing_appdata_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._legacy_root(root)
            (root / "appdata").mkdir()
            (root / "appdata" / "citygen.json").write_text('{"new": true}', encoding="utf-8")

            paths._migrate_legacy_data(root, installed=True)

            self.assertTrue((root / "artifacts").is_dir())  # not merged into an existing appdata/
            self.assertEqual((root / "appdata" / "citygen.json").read_text(encoding="utf-8"), '{"new": true}')


class MoveWorldsTests(unittest.TestCase):
    """The worlds built with 2.1.0 and before, in appdata/05_world/saves/, are in appdata/worlds/ now."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "appdata"
        self.old, self.new = self.data / "05_world" / "saves", self.data / "worlds"

    def world(self, folder, name, content):
        (folder / name).mkdir(parents=True)
        (folder / name / "level.dat").write_text(content)

    def move(self):
        paths._migrate_legacy_data(self.data.parent, installed=False)

    def test_they_all_move_beside_the_ones_there(self):
        self.world(self.old, "World 1", "one")
        self.world(self.old, "World 2", "two")
        self.world(self.new, "World 3", "three")
        self.move()

        self.assertEqual({path.name: (path / "level.dat").read_text() for path in self.new.iterdir()},
                         {"World 1": "one", "World 2": "two", "World 3": "three"})
        self.assertFalse((self.data / "05_world").exists())

    def test_a_world_of_the_same_name_is_never_overwritten(self):
        self.world(self.old, "World 1", "old")
        self.world(self.new, "World 1", "new")
        self.move()

        self.assertEqual((self.new / "World 1" / "level.dat").read_text(), "new")
        self.assertEqual((self.old / "World 1" / "level.dat").read_text(), "old")

    def test_one_that_cant_be_moved_stays_and_the_rest_go(self):
        self.world(self.old, "World 1", "in use")
        self.world(self.old, "World 2", "two")
        rename = Path.rename

        def in_use(path, target):
            if path.name == "World 1":
                raise PermissionError(path)
            return rename(path, target)

        with mock.patch.object(Path, "rename", in_use):
            self.move()

        self.assertEqual((self.old / "World 1" / "level.dat").read_text(), "in use")
        self.assertEqual((self.new / "World 2" / "level.dat").read_text(), "two")

    def test_nothing_is_made_where_there_were_none(self):
        self.data.mkdir()
        self.move()

        self.assertEqual(list(self.data.iterdir()), [])
