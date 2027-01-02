"""Extract: the source world, its areas, the roads, the region map over the world's top-down preview
(:func:`citygen.tools.render_topdown.cached_topdown_preview`), and the extraction run.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from citygen import step1_extract
from citygen.tools import render_topdown
from citygen.gui import files, worlds
from citygen.gui.server import image
from citygen.paths import (
    BUILDS_RENDERS, CONTACT_SHEETS, DEFAULT_WORLD, EXTRACTION_STAMP, ROADS_RENDERS,
    WORLD_PREVIEW_CACHE,
)
from citygen.settings import Area, ROAD_SETS, SAMPLE_AREAS
from citygen.tools.contact_sheet import sheet_grid
from citygen.tools.world_reader import (
    detect_world_data_version, has_region_files, release_name_for, RELEASE_NAMES, resolve_region_dir,
)


# --- Settings: source world, areas, roads, and the version stamp

# Sentinel meaning "no explicit paste target chosen" in the selector.
_AUTO_VERSION = "auto"

# The roads are one of ROAD_SETS, or the user's own, from the source world's road area.
_OWN_ROADS = "own"
_DEFAULT_ROADS = next(iter(ROAD_SETS))

_BUILDING_AREAS = tuple(SAMPLE_AREAS)   # house, landmark: a city needs either


def _saved_areas(corners):
    """Areas as they're saved, from their ``(start, end)`` block corners."""
    return [{"start": list(start), "end": list(end)} for start, end in corners]


def default_extraction():
    return {
        "world_path": DEFAULT_WORLD,
        "target_version": _AUTO_VERSION,
        "roads": _DEFAULT_ROADS,
        "road": [],
        **{key: _saved_areas(corners) for key, corners in SAMPLE_AREAS.items()},
    }


def _version_selector_items(min_data_version):
    """The paste-target dropdown's values, newest first after ``_AUTO_VERSION`` (which the page words).

    Indicator only: it lists the MC versions the output can be pasted into
    -- the source version and newer -- so the user can confirm the target. It
    does not affect the stamp, which is always the source version (see
    world_reader.source_data_version). When min_data_version is given, only versions at
    or above it are listed.
    """
    return [_AUTO_VERSION] + [
        name
        for dv, name in sorted(RELEASE_NAMES.items(), reverse=True)
        if min_data_version is None or dv >= min_data_version
    ]


# --- The tab

# Extract's reports are coalesced into this many buckets per step, so the page isn't sent events that don't move its bar.
PROGRESS_BUCKETS = 100


def coalesce(report):
    """Extract's ``report(step, completed, total)``, dropping the reports that wouldn't move the bar but keeping each
    step's completion."""
    last = None

    def on_progress(step, completed, total):
        nonlocal last
        reached = step, total, completed * PROGRESS_BUCKETS // total
        if reached != last:
            last = reached
            report(step, completed, total)

    return on_progress


def _corners(saved_areas):
    """The ``(start, end)`` block corners of each saved area. Before 2.3.0 there was only one, not in a list."""
    corners = []
    for area in saved_areas if isinstance(saved_areas, list) else [saved_areas]:
        start, end = (area.get("start"), area.get("end")) if isinstance(area, dict) else (None, None)
        if isinstance(start, list) and isinstance(end, list) and len(start) == len(end) == 3:
            corners.append((tuple(int(v) for v in start), tuple(int(v) for v in end)))
    return corners


def _roads(saved):
    """Which roads the saved extraction uses. Before 2.3.0 it only had a road area, the sample world's own among them."""
    own = _corners(saved.get("road"))
    roads = saved.get("roads")
    if roads is None and own:
        in_sample = worlds.same_folder(str(saved.get("world_path", "")), DEFAULT_WORLD)
        roads = next((name for name, corners in ROAD_SETS.items() if in_sample and own == [corners]), _OWN_ROADS)
    return roads if roads in ROAD_SETS or (roads == _OWN_ROADS and own) else _DEFAULT_ROADS


# --- Keeping the pieces between launches


def _extraction_stamp(saved):
    """Everything the extracted pieces depend on: the world and its region files as they are, the areas, the roads, and
    the app that extracts them (another build of it may do it differently, or come with other roads)."""
    def as_it_is(path):
        stat = os.stat(path)
        return [os.path.basename(path), stat.st_size, stat.st_mtime_ns]

    world = str(saved.get("world_path", ""))
    regions = sorted(Path(resolve_region_dir(world)).glob("*.mca"))
    roads = _roads(saved)
    return {
        "app": as_it_is(sys.executable if getattr(sys, "frozen", False) else step1_extract.__file__),
        "world": world,
        "regions": [as_it_is(path) for path in regions],
        "areas": {key: saved.get(key) for key in _BUILDING_AREAS},
        "roads": saved.get("road") if roads == _OWN_ROADS else roads,
    }


def extraction_is_current():
    """Whether the pieces in ``appdata/``, from an earlier launch, are what extracting again would make."""
    saved = files.load_settings().get("extraction") or default_extraction()
    try:
        with open(EXTRACTION_STAMP, encoding="utf-8") as fh:
            return files.extracted_assets_ready() and json.load(fh) == _extraction_stamp(saved)
    except (OSError, ValueError):
        return False


class ExtractTab:
    """The Extract tab's calls. The saved ``extraction`` section is the tab's state.

    An error is ``{"error": {"code", "detail"}}``, which the page words.
    """

    def __init__(self, settings, runner, emit, *, pick_folder, thread_factory):
        self._settings = settings
        self._runner = runner
        self._emit = emit
        self._pick_folder = pick_folder
        self._thread_factory = thread_factory
        self._search = None   # the search for worlds under way, by the page's number for it

    def _saved(self):
        saved = self._settings.get("extraction") or default_extraction()
        if "roads" not in saved and worlds.same_folder(str(saved.get("world_path", "")), DEFAULT_WORLD):
            # Saved before 2.3.0, which moved the sample world's buildings but not its roads.
            return {**saved, "roads": _roads(saved), **{key: default_extraction()[key] for key in _BUILDING_AREAS}}
        return saved

    def _save(self, state):
        self._settings.set("extraction", state)

    def world_path(self):
        """The source world's folder, as saved: the bundled sample world until the user picks another."""
        return str(self._saved().get("world_path", "")).strip()

    def world_ready(self):
        path = self.world_path()
        return bool(path) and has_region_files(path)

    def ready(self):
        saved = self._saved()
        return self.world_ready() and any(_corners(saved.get(key)) for key in _BUILDING_AREAS)

    def view(self):
        """The tab as the page draws it: the saved state plus what's derived from the world."""
        saved = self._saved()
        path = self.world_path()
        version = detect_world_data_version(path) if path else None
        versions = _version_selector_items(version)
        target = saved.get("target_version", _AUTO_VERSION)
        if target not in versions:
            target = _AUTO_VERSION
        return {
            "worldPath": path,
            "worldName": worlds.world_name(path),
            "sampleWorld": worlds.same_folder(path, DEFAULT_WORLD),   # which the page names
            "worldReady": self.world_ready(),
            "sourceVersion": release_name_for(version) if version is not None else "",
            "versions": versions,
            "targetVersion": target,
            "areas": {key: bool(_corners(saved.get(key))) for key in _BUILDING_AREAS},   # whether each has any
            "roads": _roads(saved),
            "roadChoices": [*ROAD_SETS, _OWN_ROADS],
        }

    def sheets(self):
        """The contact sheets of the pieces there are already, kept from the last launch, or None."""
        if not files.extracted_assets_ready():
            return None
        return {name: image(sheet) for name, sheet in CONTACT_SHEETS.items()}

    def set_target_version(self, value):
        self._save({**self._saved(), "target_version": value})

    def find_worlds(self, search):
        """Look for the user's worlds, answering with ``worlds`` events that name the ``search`` they belong to: some
        ``worlds`` at a time as they're found, those of the last search at once, then ``done``. The bundled world comes
        before them all, as ``sample``."""
        self._search = search
        self._emit("worlds", {"search": search, "sample": worlds.describe_world(DEFAULT_WORLD)})

        def stopped():
            return self._search != search

        def show(saves):
            found = [worlds.describe_world(folder) for folder in worlds.worlds_in(saves)]
            if found and not stopped():
                self._emit("worlds", {"search": search, "worlds": found})
            return bool(found)

        def worker():
            try:
                known = [saves for saves in self._known_saves() if show(saves)]
                skip = [*worlds.skipped_folders(), *known]
                for saves in worlds.find_saves(worlds.search_starts(), skip=skip, stopped=stopped):
                    known.append(saves)
                    self._settings.set("worlds", {"saves": known})
                    show(saves)
            finally:
                if not stopped():
                    self._emit("worlds", {"search": search, "done": True})

        self._thread_factory(target=worker, daemon=True).start()

    def stop_finding_worlds(self):
        self._search = None

    def _known_saves(self):
        """The ``saves`` folders found by earlier searches."""
        known = (self._settings.get("worlds") or {}).get("saves")
        return [path for path in known if isinstance(path, str)] if isinstance(known, list) else []

    def choose_world(self, folder):
        """Extract from the world in ``folder``; a new world clears the areas and the pipeline's artifacts, and the
        bundled one brings its own areas, back too if they were moved. Roads that come with the app stay; the user's own
        were the old world's.

        Returns ``{"changed": True}``, ``{"warning": {"code": "not_a_world", ...}}``, or ``{}`` when it's the world
        there is already.
        """
        if not has_region_files(folder):
            return {"warning": {"code": "not_a_world", "detail": folder}}
        saved, sample = self._saved(), default_extraction()
        is_sample = worlds.same_folder(folder, DEFAULT_WORLD)
        roads = _roads(saved)
        if worlds.same_folder(folder, self.world_path()) and (
            not is_sample or roads != _OWN_ROADS and all(saved.get(key) == sample[key] for key in _BUILDING_AREAS)
        ):
            return {}
        if is_sample:
            state = sample
        else:
            state = {**saved, "world_path": folder, **{key: [] for key in ("road", *_BUILDING_AREAS)}}
        self._save({**state, "roads": roads if roads in ROAD_SETS else _DEFAULT_ROADS})
        files.clear_pipeline_artifacts()
        return {"changed": True}

    def browse_world(self):
        """Ask for a folder, and choose the world it is, is inside of, or holds (:func:`citygen.gui.worlds.worlds_at`).

        Returns what :meth:`choose_world` does, ``{}`` when cancelled, or ``{"worlds": [...]}`` when it holds several.
        """
        folder = self._pick_folder(self._browse_from())
        if not folder:
            return {}
        found = worlds.worlds_at(folder)
        if len(found) > 1:
            return {"worlds": [worlds.describe_world(path) for path in found]}
        return self.choose_world(found[0] if found else folder)

    def _browse_from(self):
        """Where the folder picker opens: beside the world in use, or for the sample world, where the user's are."""
        path = self.world_path()
        if path and not worlds.same_folder(path, DEFAULT_WORLD) and os.path.isdir(path):
            return os.path.dirname(os.path.normpath(path))
        return next((saves for saves in self._known_saves() if os.path.isdir(saves)), str(Path.home()))

    def chosen_areas(self, key):
        """The areas the region map opens with: those saved, or on the sample world, its own."""
        saved = _corners(self._saved().get(key))
        if not saved and worlds.same_folder(self.world_path(), DEFAULT_WORLD):
            saved = {"road": [ROAD_SETS[_DEFAULT_ROADS]], **SAMPLE_AREAS}[key]
        return _saved_areas(saved)

    def set_areas(self, key, areas):
        """Save the areas of ``key``. Choosing the roads' is choosing one's own roads."""
        saved = self._saved()
        roads = _OWN_ROADS if key == "road" else _roads(saved)
        self._save({**saved, "roads": roads, key: _saved_areas(_corners(areas))})

    def set_roads(self, name):
        """Use one of the road sets that come with the app."""
        if name in ROAD_SETS:
            self._save({**self._saved(), "roads": name})

    def load_world_map(self):
        """Render (or load the cached) top-down world preview; answers with ``worldMap`` events: progress, the map so
        far (``partial``) while it's drawn, then the map."""
        save_path = self.world_path()
        if not save_path or not has_region_files(save_path):
            return {"error": {"code": "no_world"}}

        drawn = 0.0   # how far down the map has been drawn, from 0 to 1: the progress just before each snapshot

        def on_progress(done, total):
            nonlocal drawn
            drawn = done / total
            self._emit("worldMap", {"completed": done, "total": total})

        def on_partial(path, meta):
            self._emit("worldMap", {**image(path), "meta": meta, "partial": True, "drawn": drawn})

        def worker():
            try:
                png_path, meta = render_topdown.cached_topdown_preview(
                    save_path, WORLD_PREVIEW_CACHE, on_progress=on_progress, on_partial=on_partial,
                )
            except Exception as exc:  # boundary: surface any preview-load failure in the map
                self._emit("worldMap", {"error": str(exc).strip() or None})
                return
            self._emit("worldMap", {**image(png_path), "meta": meta})

        self._thread_factory(target=worker, daemon=True).start()
        return {}

    def run(self):
        """Start the extraction on the saved world and areas."""
        if self._runner.is_running("extract"):
            return {"error": {"code": "running"}}
        saved = self._saved()
        if not self.ready():
            return {"error": {"code": "areas_missing"}}
        save = self.world_path()
        areas = {key: [Area.between(*corners) for corners in _corners(saved.get(key))] for key in ("road", *_BUILDING_AREAS)}
        roads = _roads(saved)
        if roads != _OWN_ROADS:
            areas["road"] = roads

        # Each piece's render is saved as <its name>.png before its progress names it: shown as it lands.
        renders = {
            "road_sheet": ("roads", ROADS_RENDERS), "house_sheet": ("houses", BUILDS_RENDERS),
            "landmark_sheet": ("landmarks", BUILDS_RENDERS),
        }

        def job(report):
            coalesced = coalesce(report)

            def on_progress(step, completed, total, detail=None):
                if step in renders and detail:   # before the coalescing, which would drop some pieces
                    viewer, folder = renders[step]
                    piece = Path(folder) / f"{detail}.png"
                    if piece.is_file():
                        sheet = sheet_grid(total // 2)   # a render and a place on the sheet each, then the sheet
                        self._emit("piece", {"viewer": viewer, "index": completed, "sheet": sheet, **image(piece)})
                coalesced(step, completed, total)

            stamp = _extraction_stamp(saved)
            Path(EXTRACTION_STAMP).unlink(missing_ok=True)
            step1_extract.run(save, areas, on_progress)
            os.makedirs(os.path.dirname(EXTRACTION_STAMP), exist_ok=True)
            with open(EXTRACTION_STAMP, "w", encoding="utf-8") as fh:
                json.dump(stamp, fh)

        self._runner.start("extract", job, on_success=lambda _result: {
            "images": {name: image(sheet) for name, sheet in CONTACT_SHEETS.items()},
        })
        return {}
