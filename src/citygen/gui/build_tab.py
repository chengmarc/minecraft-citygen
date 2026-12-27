"""The Build tab: the city its settings make, shown at once, and the build that writes it into a world.

Showing a city only works out what goes where; the build goes on from there, so the city on show is the one that's built.
"""

from __future__ import annotations

import json
import os
import random
import traceback

from citygen import step2_build
from citygen.core.city_scene import pack, piece_pictures, plan_scene
from citygen.gui import files
from citygen.gui.form import build_algo, ConfigError, default_state, form_values
from citygen.gui.server import file_url, image
from citygen.paths import (
    BUILD_CATALOG, BUILDS_SCHEM, city_render_path, CITY_SCENE, city_scene_path, exported_world_path,
)

_SEED_MAX = 2_147_483_647


def _new_seed(current_seed):
    seed = str(random.randint(0, _SEED_MAX))
    while seed == current_seed:
        seed = str(random.randint(0, _SEED_MAX))
    return seed


def _extraction():
    """Which extraction the pieces are from: when it wrote the catalog, the last thing each one does."""
    return os.stat(BUILD_CATALOG).st_mtime_ns


class BuildTab:
    """The Build tab's calls. An error is ``{"error": {"code", "detail"}}``, which the page words.

    ``world_path()`` is the source world chosen on Extract, which the build writes the city into.
    """

    def __init__(self, settings, runner, emit, *, world_path):
        self._settings = settings
        self._runner = runner
        self._emit = emit
        self._world_path = world_path
        self._built = ""   # the folder of the last world built
        self._asked = 0   # how many times a city was asked for, so only the last one is worked out
        self._planned = None   # the city on show: (its seed, settings and extraction, its plan)
        self._pictures = None   # the extracted pieces' pictures: (the extraction they're of, their places on the sheet)

    def state(self):
        saved = self._settings.get("algo") or default_state()
        return {**saved, "algo": form_values(saved.get("algo"))}

    def save(self, state):
        self._settings.set("algo", state)

    def _algo(self, state):
        try:
            return build_algo(form_values(state.get("algo"))), None
        except ConfigError as exc:
            return None, {"code": "invalid_config", "detail": str(exc)}

    def show_city(self, state, fresh):
        """Show the city of these settings, with a ``fresh`` seed or the one it has; returns the saved state, or the
        error to show. The page hears back by a ``scene`` event."""
        if self._runner.is_running("build"):
            return {"error": {"code": "running"}}
        seed = str(state.get("seed", "")).strip()
        if fresh or not seed.isdigit():
            state = {**state, "seed": _new_seed(seed)}
        self.save(state)
        algo, error = self._algo(state)
        if error:
            return {"error": error}
        self._asked += 1
        asked, seed = self._asked, int(state["seed"])

        def job():
            if asked == self._asked:   # not overtaken while it waited
                city = self._city(seed, algo)
                plan = step2_build.plan(seed, algo)
                self._planned = city, plan
                self._send_scene(seed, plan, building=False)

        self._runner.aside("build", job)
        return {"state": state}

    @staticmethod
    def _city(seed, algo):
        """What a plan depends on: its seed, its settings, and the extracted pieces as they are."""
        try:
            return seed, algo, _extraction()
        except OSError:
            return seed, algo, None

    def run_build(self, state):
        """Start the build of the city on show, into a copy of the source world chosen on Extract."""
        if self._runner.is_running("build"):
            return {"error": {"code": "running"}}
        self.save(state)
        seed = str(state.get("seed", "")).strip()
        try:
            int(seed)
        except ValueError:
            return {"error": {"code": "invalid_seed"}}
        algo, error = self._algo(state)
        if error:
            return {"error": error}
        save = self._world_path()

        def job(report):
            city, plan = self._planned or (None, None)
            step2_build.run(
                int(seed), algo, save, report, lambda *plan: self._show_scene(int(seed), *plan),
                known=plan if city == self._city(int(seed), algo) else None,
            )
            self._built = exported_world_path(seed)
            return seed

        self._runner.start("build", job, on_success=lambda seed: {"images": {"city": image(city_render_path(seed))}})
        return {}

    def _show_scene(self, seed, *plan):
        """Have the page put the city up while the build runs. It's only to watch: whatever goes wrong, the build goes
        on, and shows its render at the end."""
        try:
            self._send_scene(seed, plan, building=True)
        except Exception:
            traceback.print_exc()

    def _send_scene(self, seed, plan, *, building):
        network, placements, catalog, road_pieces = plan
        os.makedirs(CITY_SCENE, exist_ok=True)
        extraction = _extraction()
        sheet = os.path.join(CITY_SCENE, "pieces.png")
        if self._pictures is None or self._pictures[0] != extraction or not os.path.exists(sheet):
            picture, places = pack(piece_pictures(road_pieces, catalog, BUILDS_SCHEM))
            picture.save(sheet, compress_level=1)
            self._pictures = extraction, places
        path = city_scene_path(seed)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(plan_scene(seed, network, placements, catalog, road_pieces, self._pictures[1]), fh,
                      separators=(",", ":"))
        self._emit("scene", {"plan": file_url(path), "sheet": file_url(sheet), "building": building})

    def show_world(self):
        """Open the folder of the world just built, for the user to copy into saves/."""
        try:
            files.show_in_file_manager(self._built)
        except OSError as exc:
            return {"error": {"code": "worlds_folder", "detail": str(exc)}}
        return {}
