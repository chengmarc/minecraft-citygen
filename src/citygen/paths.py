"""Runtime paths: app/resource roots, the app's data folder, and where each output goes."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

APP_NAME = "MC CityGen"
SOURCE_ROOT = str(Path(__file__).resolve().parents[1])  # src/, which holds the citygen package and the app icon
_REQUIRED_PACKAGE_DIRS = ("citygen",)
_REPO_MARKERS = (".git", "pyproject.toml")


def _norm(path: os.PathLike[str] | str) -> str:
    return os.path.normpath(str(path))


def _resource_root() -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return _norm(base)
    return _norm(SOURCE_ROOT)


def _repo_checkout_root(path: str) -> str:
    package_root = Path(path).resolve()
    if not all((package_root / name).is_dir() for name in _REQUIRED_PACKAGE_DIRS):
        return ""
    if any((package_root / marker).exists() for marker in _REPO_MARKERS):
        return _norm(package_root)
    parent = package_root.parent
    if any((parent / marker).exists() for marker in _REPO_MARKERS):
        return _norm(parent)
    return ""


def _user_data_root() -> str:
    """Per-user writable data dir, following each platform's convention."""
    home = Path.home()
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(home / "AppData" / "Roaming")
        return _norm(Path(base) / APP_NAME)
    if sys.platform == "darwin":
        return _norm(home / "Library" / "Application Support" / APP_NAME)
    xdg_data_home = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg_data_home) if xdg_data_home else home / ".local" / "share"
    return _norm(base / APP_NAME)


def _package_family_name() -> str:
    """The MSIX package family name when running as a packaged (Store) app, else ''."""
    if not sys.platform.startswith("win"):
        return ""
    import ctypes

    try:
        get_family_name = ctypes.windll.kernel32.GetCurrentPackageFamilyName
    except AttributeError:  # pre-Windows 8
        return ""
    length = ctypes.c_uint32(0)
    # APPMODEL_ERROR_NO_PACKAGE (15700) when unpackaged; ERROR_INSUFFICIENT_BUFFER (122) when packaged.
    if get_family_name(ctypes.byref(length), None) != 122:
        return ""
    buffer = ctypes.create_unicode_buffer(length.value)
    if get_family_name(ctypes.byref(length), buffer) != 0:
        return ""
    return buffer.value


def _packaged_data_root(family_name: str) -> str:
    """Per-user data dir for the MSIX build, at its real (not virtualized) location.

    A packaged app's writes under AppData are silently redirected into its package
    folder, where Explorer cannot follow the original path. Writing straight to the
    redirect target keeps "open saves folder" working and still gets wiped on uninstall.
    """
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return _norm(Path(base) / "Packages" / family_name / "LocalCache" / "Local" / APP_NAME)


def _is_writable_dir(path: Path) -> bool:
    # os.access(W_OK) on Windows only checks the read-only attribute, which folders
    # ignore, so it reports Program Files as writable. Probe with a real file instead.
    try:
        with tempfile.TemporaryFile(dir=path):
            pass
    except OSError:
        return False
    return True


def _frozen_app_root() -> str:
    family_name = _package_family_name()
    if family_name:
        return _packaged_data_root(family_name)
    exe_root = Path(sys.executable).resolve().parent
    if _is_writable_dir(exe_root):
        return _norm(exe_root)
    return _user_data_root()


def _app_root() -> str:
    if getattr(sys, "frozen", False):
        return _frozen_app_root()
    repo_root = _repo_checkout_root(SOURCE_ROOT)
    if repo_root:
        return repo_root
    return _user_data_root()


def _app_data() -> str:
    """Everything the app writes: beside the installed app or in the user's data folder; from a checkout, in the package,
    where git ignores it."""
    in_checkout = not getattr(sys, "frozen", False) and _repo_checkout_root(SOURCE_ROOT)
    return str(Path(SOURCE_ROOT) / "citygen" / "appdata" if in_checkout else Path(ROOT) / "appdata")


RESOURCE_ROOT = _resource_root()
ROOT = _app_root()
DATA = str(Path(RESOURCE_ROOT) / "citygen" / "data")  # what ships with the app: the sample world, block colours
# The window icon: an .ico the release build renders from src/shared/app-icon.svg and bundles beside the app; from a
# checkout, that build's copy, or none until `python packaging/build_windows_release.py --icon-only` has made it.
_APP_ICON_CANDIDATES = (Path(RESOURCE_ROOT) / "app-icon.ico", Path(ROOT) / "build" / "packaging" / "app-icon.ico")
APP_ICON = str(next((path for path in _APP_ICON_CANDIDATES if path.is_file()), _APP_ICON_CANDIDATES[0]))
DEFAULT_WORLD = str(Path(DATA) / "default_world")
WORLD_ICON = str(Path(DEFAULT_WORLD) / "icon.png")  # save-list icon of the bundled world and every exported city
# Everything the app writes: pipeline outputs, exported worlds, caches, and the saved settings.
APP_DATA = _app_data()
SETTINGS = str(Path(APP_DATA) / "citygen.json")


def _migrate_legacy_data(root: Path) -> None:
    """Move an installed copy's data from earlier versions to where it is now: from 1.3.0 and before, root/artifacts/ and
    root/src/config/citygen.json into appdata/; and from 2.1.0 and before, the exported worlds in appdata/05_world/saves/
    into appdata/worlds/.

    A failed move leaves the old data where it was, for the user to copy; clearing appdata/ leaves it alone too
    (:func:`citygen.gui.files.clear_pipeline_artifacts`).
    """
    old_data, new_data = root / "artifacts", root / "appdata"
    old_settings, new_settings = root / "src" / "config" / "citygen.json", new_data / "citygen.json"
    try:
        if old_data.is_dir() and not new_data.exists():
            old_data.rename(new_data)
        if old_settings.is_file() and not new_settings.exists():
            new_data.mkdir(parents=True, exist_ok=True)
            old_settings.replace(new_settings)
            (root / "src" / "config").rmdir()   # it held only the settings
            (root / "src").rmdir()
    except OSError:
        pass
    _move_worlds(new_data / "05_world" / "saves", new_data / "worlds")


def _move_worlds(old: Path, new: Path) -> None:
    """Move each world in ``old`` into ``new``, then ``old`` and its parent if that empties them. A world that can't be
    moved, or whose name is taken there, stays."""
    if not old.is_dir():
        return
    try:
        new.mkdir(parents=True, exist_ok=True)
        worlds = list(old.iterdir())
    except OSError:
        return
    for world in worlds:
        try:
            if not (new / world.name).exists():
                world.rename(new / world.name)
        except OSError:
            pass
    try:
        old.rmdir()
        old.parent.rmdir()
    except OSError:
        pass


if getattr(sys, "frozen", False):
    _migrate_legacy_data(Path(ROOT))


def _data_dir(*parts: str) -> str:
    return str(Path(APP_DATA).joinpath(*parts))


# What each step makes, in a folder named after it, and the worlds the builds are exported as:
#   extract/  roads/, buildings/ and their catalog, the source world's map, and what they were all made from
#   build/    each city's schematic, render and scene
#   worlds/   one world per city, which nothing here ever clears
EXTRACTED = _data_dir("extract")
EXTRACTION_STAMP = _data_dir("extract", "made_from.json")  # what the pieces were made from (gui/extract_tab.py)

ROADS_SCHEM = _data_dir("extract", "roads", "schem")
ROADS_RENDERS = _data_dir("extract", "roads", "renders")

BUILDS_SCHEM = _data_dir("extract", "buildings", "schem")
BUILDS_RENDERS = _data_dir("extract", "buildings", "renders")
BUILD_CATALOG = _data_dir("extract", "buildings", "catalog.json")

# The Extract tab's three pictures: each kind of piece in one labelled grid.
CONTACT_SHEETS = {
    "roads": str(Path(ROADS_RENDERS) / "_contact_sheet.png"),
    "houses": str(Path(BUILDS_RENDERS) / "_houses.png"),
    "landmarks": str(Path(BUILDS_RENDERS) / "_landmarks.png"),
}

CITY_SCHEM = _data_dir("build", "schem")
CITY_RENDERS = _data_dir("build", "renders")
CITY_SCENE = _data_dir("build", "scene")  # what the Build tab puts up while it runs: the pieces' pictures and the plan

# Standalone MC worlds exported from the final city (one folder per seed).
SAVES = _data_dir("worlds")
LEGACY_SAVES = _data_dir("05_world")  # where they were until 2.1.0: only what couldn't be moved is still there
EXPORTED_WORLD_NAME = f"{APP_NAME} World"

# Cached top-down world renders for the GUI region selector.
WORLD_PREVIEW_CACHE = _data_dir("extract", "map")

COLOR_RENDER_CSV = str(Path(DATA) / "color_render.csv")


# Per-seed artifacts: every stage and the GUI derive these names from here.
def city_schem_path(seed) -> str:
    return str(Path(CITY_SCHEM) / f"seed_{seed}.schem")


def city_scene_path(seed) -> str:
    return str(Path(CITY_SCENE) / f"seed_{seed}.json")


def city_render_path(seed) -> str:
    return str(Path(CITY_RENDERS) / f"seed_{seed}.png")


def exported_world_name(seed) -> str:
    return f"{EXPORTED_WORLD_NAME} {seed}"


def exported_world_path(seed) -> str:
    return str(Path(SAVES) / exported_world_name(seed))
