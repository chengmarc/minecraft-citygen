"""Build the cities in scenes.json again, without the app, and keep their pictures in build/scenes/<name>/.

Each runs Extract, the plan Build shows first, and its construction and render, with the recorded values; no world is exported, as
the screenshots only need the pictures. Like the app's launch, this clears appdata/ but for the exported worlds and the
saved settings, so it refuses to run with the app open.

promo/generator/render.py runs this for any city whose pictures are missing. Run it yourself after changing the pipeline or a city:
python promo/generator/shared/cities/replay_scenes.py [name ...]
"""

from __future__ import annotations

import ctypes
import json
import shutil
import sys
import time
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "src"))

from citygen import step1_extract, step2_build   # noqa: E402
from citygen.core.city_scene import pack, piece_pictures, plan_scene   # noqa: E402
from citygen.gui import files   # noqa: E402
from citygen.gui.form import build_algo, form_values   # noqa: E402
from citygen.paths import (   # noqa: E402
    APP_NAME, BUILDS_SCHEM, city_render_path, CONTACT_SHEETS, DEFAULT_WORLD,
)
from citygen.sample_world import DEFAULT_ROADS, DEFAULT_STYLE, SAMPLE_STYLES   # noqa: E402
from citygen.settings import Area   # noqa: E402
from citygen.tools.world_reader import source_data_version   # noqa: E402

CITIES = Path(__file__).resolve().parent
SCENES = CITIES / "scenes.json"
PICTURES = CITIES.parents[3] / "build" / "scenes"


def _window_program(hwnd):
    """The name of the program that owns window ``hwnd``, in lower case, or "" if Windows won't say."""
    process_id = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.restype = wintypes.HANDLE
    process = kernel32.OpenProcess(0x1000, False, process_id.value)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not process:
        return ""
    path = ctypes.create_unicode_buffer(1024)
    size = wintypes.DWORD(len(path))
    kernel32.QueryFullProcessImageNameW(wintypes.HANDLE(process), 0, path, ctypes.byref(size))
    kernel32.CloseHandle(wintypes.HANDLE(process))
    return Path(path.value).name.lower()


def app_is_open():
    """Whether the app's window is up. Its title bar doesn't draw the title, but the window keeps it.

    File Explorer titles a window after its folder, so a folder named like the app doesn't count. Any other window of
    that name does, even one whose owner Windows won't name: better to refuse than to clear appdata/ under the app.
    """
    if sys.platform != "win32":
        return False
    find = ctypes.windll.user32.FindWindowExW
    find.restype = wintypes.HWND
    find.argtypes = (wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR)
    hwnd = find(None, None, None, APP_NAME)
    while hwnd:
        if _window_program(hwnd) != "explorer.exe":
            return True
        hwnd = find(None, hwnd, None, APP_NAME)
    return False


def areas(scene):
    """The scene's roads and areas: its own, else those of its style of the sample world, a fresh install's if it names none."""
    own = {key: [(area["start"], area["end"]) for area in chosen] for key, chosen in scene.get("areas", {}).items()}
    return {"road": scene.get("roads", DEFAULT_ROADS),
            **{key: [Area.between(*corners) for corners in chosen] for key, chosen in {**SAMPLE_STYLES[scene.get("style", DEFAULT_STYLE)], **own}.items()}}


def replay(name, scene):
    """Build one scene, and return where its pictures are."""
    seed = int(scene["seed"])
    save = scene.get("world", DEFAULT_WORLD)
    algo = build_algo(form_values(scene.get("algo")))

    def quiet(*_report):
        pass

    files.clear_pipeline_artifacts()
    step1_extract.run(save, areas(scene), quiet)
    city = step2_build.construct(seed, algo, source_data_version(save), quiet)
    step2_build.render(seed, city)

    folder = PICTURES / name
    folder.mkdir(parents=True, exist_ok=True)
    pictures = {
        **CONTACT_SHEETS,
        "city-render": city_render_path(seed),
    }
    for picture, source in pictures.items():
        shutil.copyfile(source, folder / f"{picture}.png")
    network, placements, catalog, road_pieces = step2_build.plan(seed, algo)
    sheet, places = pack(piece_pictures(road_pieces, catalog, BUILDS_SCHEM))
    sheet.save(folder / "pieces.png")
    plan = plan_scene(seed, network, placements, catalog, road_pieces, places)
    (folder / "plan.json").write_text(json.dumps(plan, separators=(",", ":")), encoding="utf-8")
    return folder


def main(names):
    if app_is_open():
        raise SystemExit(f"Close {APP_NAME} first: rebuilding the cities clears appdata/ underneath it.")
    scenes = json.loads(SCENES.read_text(encoding="utf-8"))
    for name in names or scenes:
        started = time.perf_counter()
        folder = replay(name, scenes[name])
        print(f"{name}: {time.perf_counter() - started:.0f}s, {folder}", flush=True)
    files.clear_pipeline_artifacts()


if __name__ == "__main__":
    main(sys.argv[1:])
