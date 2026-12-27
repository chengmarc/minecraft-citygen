"""Extract: the source world, its three sample areas, the region map over the world's top-down preview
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
from citygen.settings import BlockRegion, BuildRegion, SAMPLE_AREAS
from citygen.tools.world_reader import (
    detect_world_data_version, has_region_files, release_name_for, RELEASE_NAMES, resolve_region_dir,
)


# --- Settings: source world, sample areas, and the version stamp

# Sentinel meaning "no explicit paste target chosen" in the selector.
AUTO_VERSION = "auto"


def default_extraction_tab_config():
    return {
        "world_path": DEFAULT_WORLD,
        "target_version": AUTO_VERSION,
        **{key: {"start": list(start), "end": list(end)} for key, (start, end) in SAMPLE_AREAS.items()},
    }


def version_selector_items(min_data_version):
    """The paste-target dropdown's values, newest first after ``AUTO_VERSION`` (which the page words).

    Indicator only: it lists the MC versions the output can be pasted into
    -- the source version and newer -- so the user can confirm the target. It
    does not affect the stamp, which is always the source version (see
    world_reader.source_data_version). When min_data_version is given, only versions at
    or above it are listed.
    """
    return [AUTO_VERSION] + [
        name
        for dv, name in sorted(RELEASE_NAMES.items(), reverse=True)
        if min_data_version is None or dv >= min_data_version
    ]


# --- The tab

AREAS = tuple(SAMPLE_AREAS)   # road, house, landmark

# Extract's reports are coalesced into this many buckets per step, so the page isn't sent events that don't move its bar.
PROGRESS_BUCKETS = 100


def coalesce(report):
    """Extract's ``report(step, completed, total)``, dropping the reports that wouldn't move the bar but keeping each
    step's completion."""
    last_key = None

    def on_progress(step, completed, total):
        nonlocal last_key
        total_i = max(int(total), 1)
        completed_i = max(0, min(int(completed), total_i))
        bucket = PROGRESS_BUCKETS if completed_i >= total_i else int((completed_i * PROGRESS_BUCKETS) / total_i)
        key = (step, total_i, bucket)
        if key == last_key:
            return
        last_key = key
        report(step, completed_i, total_i)

    return on_progress


def _area_pair(area_state):
    """A saved area's ``(start, end)`` block corners, or None if it isn't selected."""
    if not isinstance(area_state, dict):
        return None
    start, end = area_state.get("start"), area_state.get("end")
    if not (isinstance(start, list) and isinstance(end, list) and len(start) == 3 and len(end) == 3):
        return None
    return tuple(int(v) for v in start), tuple(int(v) for v in end)


# --- Keeping the pieces between launches


def _extraction_stamp(saved):
    """Everything the extracted pieces depend on: the world and its region files as they are, the areas, and the app
    that extracts them (another build of it may do it differently)."""
    def as_it_is(path):
        stat = os.stat(path)
        return [os.path.basename(path), stat.st_size, stat.st_mtime_ns]

    world = str(saved.get("world_path", ""))
    regions = sorted(Path(resolve_region_dir(world)).glob("*.mca"))
    return {
        "app": as_it_is(sys.executable if getattr(sys, "frozen", False) else step1_extract.__file__),
        "world": world,
        "regions": [as_it_is(path) for path in regions],
        "areas": {key: saved.get(key) for key in AREAS},
    }


def extraction_is_current():
    """Whether the pieces in ``appdata/``, from an earlier launch, are what extracting again would make."""
    saved = files.load_saved_gui_config().get("extraction") or default_extraction_tab_config()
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
        return self._settings.get("extraction") or default_extraction_tab_config()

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
        return self.world_ready() and all(_area_pair(saved.get(key)) for key in AREAS)

    def view(self):
        """The tab as the page draws it: the saved state plus what's derived from the world."""
        saved = self._saved()
        path = self.world_path()
        version = detect_world_data_version(path) if path else None
        versions = version_selector_items(version)
        target = saved.get("target_version", AUTO_VERSION)
        if target not in versions:
            target = AUTO_VERSION
        return {
            "worldPath": path,
            "worldName": worlds.world_name(path),
            "sampleWorld": worlds.same_folder(path, DEFAULT_WORLD),   # which the page names
            "worldReady": self.world_ready(),
            "sourceVersion": release_name_for(version) if version is not None else "",
            "versions": versions,
            "targetVersion": target,
            "areas": {key: _area_pair(saved.get(key)) is not None for key in AREAS},   # whether each is chosen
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
        bundled one brings its own areas, back too if they were moved.

        Returns ``{"changed": True}``, ``{"warning": {"code": "not_a_world", ...}}``, or ``{}`` when it's the world
        there is already.
        """
        if not has_region_files(folder):
            return {"warning": {"code": "not_a_world", "detail": folder}}
        saved, sample = self._saved(), default_extraction_tab_config()
        is_sample = worlds.same_folder(folder, DEFAULT_WORLD)
        if worlds.same_folder(folder, self.world_path()) and (
            not is_sample or all(saved.get(key) == sample[key] for key in AREAS)
        ):
            return {}
        if is_sample:
            state = sample
        else:
            state = {**saved, "world_path": folder, **{key: {"start": None, "end": None} for key in AREAS}}
        self._save(state)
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

    def area_bounds(self, key):
        """The area the region map opens on: the saved selection, or the default sample area."""
        pair = _area_pair(self._saved().get(key))
        if pair is None:
            default = default_extraction_tab_config()[key]
            pair = tuple(default["start"]), tuple(default["end"])
        return {"start": list(pair[0]), "end": list(pair[1])}

    def set_area(self, key, start, end):
        self._save({**self._saved(), key: {"start": [int(v) for v in start], "end": [int(v) for v in end]}})

    def load_world_map(self):
        """Render (or load the cached) top-down world preview; answers with ``worldMap`` events: progress, the map so
        far (``partial``) while it's drawn, then the map."""
        save_path = self.world_path()
        if not save_path or not has_region_files(save_path):
            return {"error": {"code": "no_world"}}

        drawn = 0.0   # how far down the map has been drawn, from 0 to 1: the progress just before each snapshot

        def on_progress(done, total):
            nonlocal drawn
            drawn = done / total if total else 1.0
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
        pairs = {key: _area_pair(saved.get(key)) for key in AREAS}
        if not self.world_ready() or not all(pairs.values()):
            return {"error": {"code": "areas_missing"}}
        save = self.world_path()
        road_box = BlockRegion.from_xyz_pair(*pairs["road"])
        build_types = (
            BuildRegion(1, BlockRegion.from_xyz_pair(*pairs["house"])),
            BuildRegion(2, BlockRegion.from_xyz_pair(*pairs["landmark"])),
        )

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
                        self._runner.piece("extract", viewer, int(completed), image(piece))
                coalesced(step, completed, total)

            stamp = _extraction_stamp(saved)
            Path(EXTRACTION_STAMP).unlink(missing_ok=True)
            step1_extract.run(save, road_box, build_types, on_progress)
            os.makedirs(os.path.dirname(EXTRACTION_STAMP), exist_ok=True)
            with open(EXTRACTION_STAMP, "w", encoding="utf-8") as fh:
                json.dump(stamp, fh)

        self._runner.start("extract", job, on_success=lambda _result: {
            "images": {name: image(sheet) for name, sheet in CONTACT_SHEETS.items()},
        })
        return {}
