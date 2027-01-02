"""The calls the page makes, and the events it receives.

Python answers with facts and short codes; every word the page shows is in its language files (static/i18n/).
Nothing here imports pywebview. The page calls the public methods of :class:`Api`
(``window.pywebview.api.<name>``); the app answers through ``emit(event, payload)``,
which the host turns into a call to ``citygen.receive`` in the page.
"""

from __future__ import annotations

import threading

from citygen.gui import files
from citygen.gui.build_tab import BuildTab
from citygen.gui.extract_tab import ExtractTab
from citygen.gui.form import form_spec
from citygen.gui.session import Runner, Settings


class Api:
    """Every call the page can make. Methods return plain JSON-able values."""

    def __init__(self, emit, *, pick_folder, thread_factory=threading.Thread):
        self._settings = Settings()
        self._runner = Runner(emit, self._gates, thread_factory=thread_factory)
        self._extract = ExtractTab(
            self._settings, self._runner, emit, pick_folder=pick_folder, thread_factory=thread_factory,
        )
        self._build = BuildTab(self._settings, self._runner, emit, world_path=self._extract.world_path)

    def _gates(self):
        """Whether each tab's run can start: Extract needs a world and an area of buildings, Build the extracted assets."""
        return {"extract": self._extract.ready(), "build": files.extracted_assets_ready()}

    def _extraction(self):
        return {"extraction": self._extract.view(), "gates": self._gates()}

    # The whole app, on load.

    def bootstrap(self):
        return {
            "algo": self._build.state(),
            "form": form_spec(),
            "sheets": self._extract.sheets(),
            "language": (self._settings.get("language") or {}).get("code"),   # None: the page follows the system's
            **self._extraction(),
        }

    def set_language(self, code):
        self._settings.set("language", {"code": code})
        return self._extraction()

    # Build

    def save_algo(self, state):
        self._build.save(state)

    def show_city(self, state, fresh):
        return self._build.show_city(state, fresh)

    def run_build(self, state):
        return self._build.run_build(state)

    def show_world(self):
        return self._build.show_world()

    # Extract

    def set_target_version(self, value):
        self._extract.set_target_version(value)
        return self._extraction()

    def find_worlds(self, search):
        self._extract.find_worlds(search)

    def stop_finding_worlds(self):
        self._extract.stop_finding_worlds()

    def choose_world(self, path):
        return {**self._extract.choose_world(path), **self._extraction()}

    def browse_world(self):
        return {**self._extract.browse_world(), **self._extraction()}

    def area_bounds(self, key):
        return self._extract.area_bounds(key)

    def set_area(self, key, start, end):
        self._extract.set_area(key, start, end)
        return self._extraction()

    def set_roads(self, name):
        self._extract.set_roads(name)
        return self._extraction()

    def load_world_map(self):
        return self._extract.load_world_map()

    def run_extract(self):
        return self._extract.run()
