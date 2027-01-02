"""Windows release packaging command construction."""

from __future__ import annotations

import importlib.util
import json
import re
import runpy
import sys
from pathlib import Path

import pytest


def load_build_script():
    script = Path(__file__).resolve().parents[1] / "packaging" / "build_windows_release.py"
    spec = importlib.util.spec_from_file_location("build_windows_release", script)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_pyinstaller_command_bundles_the_page_and_the_data():
    build = load_build_script()

    command = build.pyinstaller_command()

    data = {value for flag, value in zip(command, command[1:]) if flag == "--add-data"}
    assert build.data_arg(build.SRC_ROOT / "citygen" / "gui" / "static", "citygen/gui/static") in data
    assert build.data_arg(build.SRC_ROOT / "shared", "shared") in data
    assert build.data_arg(build.DATA_DIR, "citygen/data") in data


@pytest.mark.parametrize("frozen", [False, True])
def test_the_entry_script_takes_its_folder_off_the_path_only_in_a_checkout(monkeypatch, frozen):
    # In the release build that folder is where PyInstaller finds every module: without it, the app can't start.
    script = Path(__file__).resolve().parents[1] / "src" / "citygen" / "application.pyw"
    monkeypatch.setattr(sys, "path", [str(script.parent), *sys.path])
    monkeypatch.setattr(sys, "frozen", frozen, raising=False)
    import citygen.gui.app   # noqa: F401  (before the script does, so nothing is loaded as if frozen)

    runpy.run_path(str(script), run_name="entry")

    assert (str(script.parent) in sys.path) == frozen


def test_msix_version_appends_the_zero_revision_the_store_requires():
    build = load_build_script()

    assert build.msix_version("1.2.0") == "1.2.0.0"


def test_msix_manifest_renders_to_valid_xml_with_the_store_identity(monkeypatch):
    import xml.etree.ElementTree as ET

    build = load_build_script()
    monkeypatch.setattr(build, "MSIX_IDENTITY_NAME", "12345Publisher.MCCityGen")
    monkeypatch.setattr(build, "MSIX_PUBLISHER", "CN=00000000-0000-0000-0000-000000000000")
    monkeypatch.setattr(build, "MSIX_PUBLISHER_DISPLAY_NAME", "Publisher")

    root = ET.fromstring(build.render_msix_manifest("1.2.0"))

    ns = {"m": "http://schemas.microsoft.com/appx/manifest/foundation/windows10"}
    identity = root.find("m:Identity", ns)
    assert identity.get("Name") == "12345Publisher.MCCityGen"
    assert identity.get("Version") == "1.2.0.0"
    assert root.find("m:Applications/m:Application", ns).get("Executable") == f"{build.APP_NAME}.exe"
    manifest = ET.tostring(root, encoding="unicode")
    assert [logo for logo in build.MSIX_LOGOS if f"Assets\\{logo}" not in manifest] == []


PROMO = Path(__file__).resolve().parents[1] / "promo"
GENERATOR = PROMO / "generator"
LISTING = PROMO / "listing"
SHARED = PROMO / "generator" / "shared"


def load_render_script():
    spec = importlib.util.spec_from_file_location("render", GENERATOR / "render.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def app_languages():
    from citygen.gui import server

    return sorted(path.stem for path in (server.STATIC / "i18n").glob("*.json"))


def captions():
    text = (GENERATOR / "store" / "captions.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


def load_listing_script():
    spec = importlib.util.spec_from_file_location("fill_import", LISTING / "fill_import.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_every_app_language_has_its_listing_and_screenshots():
    render = load_render_script()

    assert sorted(render.LANGUAGES) == app_languages()
    assert sorted(path.stem for path in (LISTING / "localization").glob("*.md")) == app_languages()
    assert sorted(captions()) == app_languages()
    for code in app_languages():
        images = [name for name, *_rest in render.IMAGES if name.startswith(f"{render.STORE}/{code}/")]
        assert len(images) == 4 + 3, code


def test_the_app_icon_png_is_rendered_from_the_svg():
    render = load_render_script()

    assert ("src/site/embedded/app-icon.png", "store/logo.html#en.tile.180", 180, 180, 1) in render.IMAGES


def test_every_list_of_languages_is_the_apps_in_the_same_order():
    from citygen.gui import server

    page = (server.STATIC / "text.js").read_text(encoding="utf-8")
    listed = re.findall(r"^  (\w+): ", re.search(r"const LANGUAGES = \{(.*?)\};", page, re.S).group(1), re.M)
    manifest = (PROMO.parent / "packaging" / "AppxManifest.xml").read_text(encoding="utf-8")
    site = (PROMO.parent / "packaging" / "build_site.py").read_text(encoding="utf-8")

    assert listed == ["en", "es", "fr", "pt", "de", "ru", "zh", "ja"]   # AGENTS.md, "Order of languages"
    assert re.findall(r'<Resource Language="(\w+)-', manifest) == listed
    assert re.findall(r"^    '[\w-]+': \('.*', '(\w+)'\),$", site, re.M) == listed
    assert list(load_render_script().LANGUAGES) == listed
    assert list(captions()) == listed


def test_every_language_captions_every_shot():
    english = captions()["en"]
    for code, words in captions().items():
        assert words["tagline"], code
        assert words["shots"].keys() == english["shots"].keys(), code
        assert len(words["facts"]) == len(english["facts"]), code
        assert all(shot["title"].count('class="brand"') == 1 for shot in words["shots"].values()), code


def test_each_listing_keeps_to_partner_centers_limits():
    listing = load_listing_script()
    english = listing.read_page(LISTING / "localization" / "en.md")
    disclaimer = english["Description"].splitlines()[-1]
    assert disclaimer.startswith("NOT AN OFFICIAL")
    checklist = (LISTING / "microsoft.md").read_text(encoding="utf-8")
    assert all(f"\n### {field}\n" in checklist for field in english)

    for code in app_languages():
        page = listing.read_page(LISTING / "localization" / f"{code}.md")

        assert list(page) == list(english), code
        assert f"(localization/{code}.md)" in checklist, code
        assert page["Description"].endswith(disclaimer), code
        assert listing.over_limits(page) == [], code


def test_the_listing_import_fills_every_language_and_keeps_the_other_fields():
    listing = load_listing_script()
    render = load_render_script()
    columns = ["en-us", "de-de", "es-es", "fr-fr", "ja-jp", "pt-br", "ru-ru", "zh-hans"]   # Partner Center's order
    names = [*listing.listing_fields("en"), "Title"]
    rows = [["Field", "ID", "Type (Type)", "default", *columns],
            *([name, str(number), "Text", "", *["old"] * 8] for number, name in enumerate(names)),
            [""] * 12]

    listing.fill(rows)

    by_field = {row[0]: row[4:] for row in rows}
    assert by_field["Title"] == ["old"] * 8
    assert by_field["Feature20"] == [""] * 8   # an old feature past the last of ours is cleared
    assert by_field["DesktopScreenshot2"][3] == "store-import/fr/screenshot-2-fr.png"
    for column, name in enumerate(columns):
        page = listing.read_page(LISTING / "localization" / f"{name[:2]}.md")
        assert by_field["Description"][column] == page["Description"], name
    filled = {path.replace("store-import/", "promo/out/store/") for field in listing.IMAGE_FILES for path in by_field[field]}
    assert filled == {name for name, *_rest in render.STORE_IMAGES if name.startswith("promo/out/store/")}


def test_the_store_listing_names_every_image():
    render = load_render_script()
    text = (LISTING / "microsoft.md").read_text(encoding="utf-8")

    for name, *_rest in render.STORE_IMAGES:
        code, file = name.split("/")[-2:]
        assert file.endswith(f"-{code}.png"), name
        assert f"\n{file.removesuffix(f'{code}.png')}<code>.png\n" in text, name


def test_the_games_name_appears_only_in_the_disclaimer_the_trademark_credit_and_the_repos_address():
    # The Store has turned down submissions that used it: see microsoft.md.
    from citygen.gui import server

    texts = [path.read_text(encoding="utf-8") for path in LISTING.rglob("*.md") if path.name != "PRIVACY.md"]
    texts += [path.read_text(encoding="utf-8") for path in (server.STATIC / "i18n").glob("*.json")]
    texts.append((GENERATOR / "store" / "captions.js").read_text(encoding="utf-8"))

    for text in texts:
        for allowed in ("not an official minecraft product", "minecraft is a trademark", "chengmarc/minecraft-citygen"):
            text = text.lower().replace(allowed, "")
        assert "minecraft" not in text


def test_every_recorded_scene_is_in_a_screenshot_or_on_the_landing_page():
    import sys

    before = sys.path[:]
    sys.path[:0] = [str(GENERATOR / "store"), str(PROMO.parent / "packaging")]
    try:
        from capture_windows import SHOTS
        from site_buildings import SETS
    finally:
        sys.path[:] = before
    recorded = json.loads((SHARED / "scenes.json").read_text(encoding="utf-8"))

    assert tuple(SHOTS) == load_render_script().SHOTS
    assert {name for name, *_rest in SHOTS.values()} | set(SETS.values()) == set(recorded)


def load_replay():
    import sys

    sys.path.insert(0, str(SHARED))
    try:
        import replay_scenes
    finally:
        sys.path.pop(0)
    return replay_scenes


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' own windows")
def test_a_window_of_the_apps_name_counts_as_the_app_unless_file_explorer_owns_it(monkeypatch):
    import ctypes
    from ctypes import wintypes

    replay_scenes = load_replay()
    create = ctypes.windll.user32.CreateWindowExW
    create.restype = wintypes.HWND
    create.argtypes = (
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
    )
    window = create(0, "STATIC", replay_scenes.APP_NAME, 0, 0, 0, 0, 0, None, None, None, None)   # never shown
    assert window
    try:
        assert replay_scenes.app_is_open()
        monkeypatch.setattr(replay_scenes, "_window_program", lambda _hwnd: "explorer.exe")
        assert not replay_scenes.app_is_open()
    finally:
        ctypes.windll.user32.DestroyWindow.argtypes = (wintypes.HWND,)
        ctypes.windll.user32.DestroyWindow(window)


def test_the_cities_are_not_rebuilt_under_an_open_app(monkeypatch):
    replay_scenes = load_replay()
    monkeypatch.setattr(replay_scenes, "app_is_open", lambda: True)
    monkeypatch.setattr(replay_scenes, "replay", lambda *_args: pytest.fail("it replayed"))
    monkeypatch.setattr(replay_scenes.files, "clear_pipeline_artifacts", lambda: pytest.fail("it cleared appdata"))

    with pytest.raises(SystemExit, match="Close"):
        replay_scenes.main(["promo"])


def test_the_site_has_every_english_screenshot_and_the_first_is_the_readmes_and_the_link_preview(tmp_path):
    from PIL import Image

    render = load_render_script()
    for number in range(1, len(render.SHOTS) + 1):
        Image.new("RGB", (2732, 1536)).save(tmp_path / f"screenshot-{number}-en.png")

    render.save_site_screenshots(tmp_path, tmp_path / "site")

    saved = sorted(path.name for path in (tmp_path / "site").iterdir())
    assert saved == sorted(path.name for path in (render.SITE / "embedded" / "readme").iterdir())
    first = f"embedded/readme/{saved[0]}"
    assert f"src/site/embedded/readme/{saved[0]}" in (PROMO.parent / "README.md").read_text(encoding="utf-8")
    with Image.open(tmp_path / "site" / saved[0]) as image:
        width, height = image.size
    for page in ("index.html", "tutorial.html"):
        text = (render.SITE / page).read_text(encoding="utf-8")
        assert f'og:image" content="https://citygen.chengmarc.com/{first}"' in text
        assert f'og:image:width" content="{width}"' in text and f'og:image:height" content="{height}"' in text


def load_recorder():
    spec = importlib.util.spec_from_file_location("record_scene", SHARED / "record_scene.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def fresh_config():
    from citygen.gui.extract_tab import default_extraction
    from citygen.gui.form import default_state

    return {"algo": {**default_state(), "seed": "7"}, "extraction": default_extraction()}


def test_a_default_city_is_recorded_as_its_seed_alone():
    assert load_recorder().scene_of(fresh_config()) == {"seed": "7"}


def test_a_city_records_only_what_differs_from_a_fresh_install():
    config = fresh_config()
    config["algo"]["algo"]["FINE"] = "40"
    config["extraction"]["house"] = [{"start": [1, 64, 2], "end": [3, 65, 4]}]
    config["extraction"]["world_path"] = "C:/mc/medieval"

    assert load_recorder().scene_of(config) == {
        "seed": "7",
        "algo": {"FINE": "40"},
        "world": "C:/mc/medieval",
        "areas": {"house": [{"start": [1, 64, 2], "end": [3, 65, 4]}]},
    }


def test_a_city_records_its_style_by_name_and_is_replayed_from_its_areas():
    from citygen.sample_world import SAMPLE_STYLES
    from citygen.settings import Area

    config = fresh_config()
    config["extraction"].update({key: [{"start": list(start), "end": list(end)} for start, end in corners]
                                 for key, corners in SAMPLE_STYLES["new_city"].items()})
    scene = load_recorder().scene_of(config)
    assert scene == {"seed": "7", "style": "new_city"}
    assert load_replay().areas(scene) == {
        "road": "modern", **{key: [Area.between(*area) for area in corners] for key, corners in SAMPLE_STYLES["new_city"].items()},
    }


def test_a_city_records_its_roads():
    config = fresh_config()
    config["extraction"]["roads"] = "medieval"
    assert load_recorder().scene_of(config) == {"seed": "7", "roads": "medieval"}

    own = [{"start": [1, 64, 2], "end": [3, 65, 4]}]
    config["extraction"].update(roads="own", road=own)
    assert load_recorder().scene_of(config) == {"seed": "7", "areas": {"road": own}}


def test_packaging_mirrors_the_app_name_from_config():
    # The build script and installer don't import citygen.paths, so they repeat the
    # name; a rename that misses one ships an installer for a missing .exe.
    from citygen.paths import APP_NAME

    build = load_build_script()
    iss = (Path(__file__).resolve().parents[1] / "packaging" / "windows_installer.iss").read_text(encoding="utf-8")

    assert (build.APP_NAME, build.MSIX_DISPLAY_NAME) == (APP_NAME, APP_NAME)
    assert f'#define AppName "{APP_NAME}"' in iss
    assert f'Filename: "{{app}}\\{APP_NAME}.exe"' in iss


def test_what_names_the_sample_worlds_buildings_by_number_finds_them():
    # The numbers and the sprites' places change with the sample world, when packaging/site_buildings.py runs again.
    root = Path(__file__).resolve().parents[1]
    modern = json.loads((root / "src/site/assets/city-planner/city-modern.json").read_text(encoding="utf-8"))

    picks = re.findall(r'data-id="(\d+)"', (root / "src/site/index.html").read_text(encoding="utf-8"))
    assert picks and set(picks) <= set(modern["cat"])

    post = (root / "promo/generator/forums/post.html").read_text(encoding="utf-8")
    sprites = json.loads(re.search(r"const SPRITES = (\{.*?\});", post)[1])
    assert sprites == {name: modern["spr"][name][:4] for name in sprites}

    scenes = json.loads((root / "promo/generator/shared/scenes.json").read_text(encoding="utf-8"))
    opening = re.search(r"^let seed = (\d+);", (root / "src/site/scripts/home-page.js").read_text(encoding="utf-8"), re.M)[1]
    assert opening == scenes["promo"]["seed"]
