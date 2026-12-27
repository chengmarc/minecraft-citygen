"""Finding the user's MC worlds.

Whichever launcher runs it, the game keeps its worlds the same way: a folder called ``saves``, holding one folder per
world, each with a ``level.dat``. That pattern is all this looks for; it knows no launcher by name.
"""

from __future__ import annotations

import base64
import os
import re
import string
import sys
from collections import deque
from pathlib import Path

import nbtlib

from citygen.paths import APP_DATA, DATA
from citygen.tools.world_reader import has_region_files, release_name_for

# Folders with a great many others in them and no worlds: they'd only slow the search down.
_SKIPPED_NAMES = {"windows", "$recycle.bin", "system volume information", "windowsapps", "node_modules", ".git"}
_MAX_ICON_BYTES = 256 * 1024   # the game's own are 64 x 64

# How far from the folder the user picked its world is looked for: up from inside one, or down from above it.
_PARENTS_TRIED = 5
_DEPTH_TRIED = 4
_FOLDERS_TRIED = 3000


def _key(path):
    return os.path.normcase(os.path.normpath(path))


def same_folder(a, b):
    return bool(a and b) and _key(a) == _key(b)


def _is_world(folder):
    return os.path.isfile(os.path.join(folder, "level.dat")) and has_region_files(folder)


def _subfolders(folder):
    """The folders in ``folder``, links left out (they can go round in circles) but for one called ``saves``, which
    players do move to another drive."""
    try:
        with os.scandir(folder) as entries:
            found = []
            for entry in entries:
                try:
                    linked = entry.is_symlink() or (hasattr(entry, "is_junction") and entry.is_junction())
                    if entry.is_dir() and (not linked or entry.name.lower() == "saves"):
                        found.append(entry.path)
                except OSError:
                    continue
            return found
    except OSError:   # not ours to read, or gone
        return []


# --- What a world is shown as


def _level_data(folder):
    try:
        return nbtlib.load(os.path.join(folder, "level.dat")).get("Data") or {}
    except Exception:  # boundary: a level.dat that can't be read is still a world, by its folder's name
        return {}


def world_name(folder, data=None):
    """A world's name in the game, without its colour codes, or else its folder's."""
    data = _level_data(folder) if data is None else data
    return re.sub("§.", "", str(data.get("LevelName", ""))).strip() or os.path.basename(folder)


def describe_world(folder):
    """What the list says of a world: its name in the game, version, when it was last played (ms), and icon."""
    data = _level_data(folder)
    version = str((data.get("Version") or {}).get("Name", ""))
    if not version and data.get("DataVersion") is not None:
        version = release_name_for(int(data["DataVersion"]))
    icon = None
    try:
        icon_path = Path(folder, "icon.png")
        if icon_path.stat().st_size <= _MAX_ICON_BYTES:
            icon = "data:image/png;base64," + base64.b64encode(icon_path.read_bytes()).decode("ascii")
    except OSError:
        pass
    return {
        "path": str(folder), "name": world_name(folder, data), "version": version,
        "played": int(data.get("LastPlayed", 0)), "icon": icon,
    }


def worlds_in(saves):
    """The worlds directly in a ``saves`` folder."""
    return [folder for folder in _subfolders(saves) if _is_world(folder)]


# --- The search


def _drives():
    if not sys.platform.startswith("win"):
        return ["/"]
    import ctypes
    fixed, removable = 3, 2   # not the network's, which could take minutes
    roots = [f"{letter}:\\" for letter in string.ascii_uppercase]
    return [root for root in roots if ctypes.windll.kernel32.GetDriveTypeW(root) in (fixed, removable)]


def search_starts():
    """Where to look, the likeliest first: programs' data, the user's folder, then every drive."""
    return [path for path in (os.environ.get("APPDATA"), str(Path.home()), *_drives()) if path]


def skipped_folders():
    """The app's own worlds, which aren't the user's to extract from, and temporary files."""
    temp = [os.environ.get(name) for name in ("TEMP", "TMP")]
    return [path for path in (APP_DATA, DATA, *temp) if path]


def find_saves(starts, *, skip=(), stopped=lambda: False):
    """Yield every ``saves`` folder with worlds in it, as it's found, nearest to each start first."""
    seen = {_key(path) for path in skip}
    for start in starts:
        queue = deque([start])
        while queue:
            if stopped():
                return
            folder = queue.popleft()
            if _key(folder) in seen:   # an earlier start's, or left out
                continue
            seen.add(_key(folder))
            if os.path.basename(folder).lower() == "saves" and worlds_in(folder):
                yield folder
                continue
            queue.extend(path for path in _subfolders(folder) if os.path.basename(path).lower() not in _SKIPPED_NAMES)


# --- The folder picker


def worlds_at(folder):
    """The worlds a picked folder means: the one it is or is inside of, or else those it holds, a few levels down."""
    picked = Path(folder)
    for path in (picked, *list(picked.parents)[:_PARENTS_TRIED]):
        if _is_world(path):
            return [str(path)]
    if has_region_files(folder):   # region files on their own: enough to extract from
        return [folder]
    found, tried = [], 0
    queue = deque([(folder, 0)])
    while queue and tried < _FOLDERS_TRIED:
        path, depth = queue.popleft()
        tried += 1
        if _is_world(path):
            found.append(path)
        elif depth < _DEPTH_TRIED:
            queue.extend((sub, depth + 1) for sub in _subfolders(path)
                         if os.path.basename(sub).lower() not in _SKIPPED_NAMES)
    return found
