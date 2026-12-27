# MC CityGen — source

MC CityGen turns a small hand-built asset set (roads and buildings marked up inside an MC world) into a complete
city, exported as a schematic and as a playable world. Everything is in one package, `citygen`, laid out by what the
app does.

## Set up

```bash
python -m pip install -e .
python -m pytest -q
pythonw src/citygen/application.pyw    # the app; add --debug for the page's developer tools (F12)
```

Use pytest: [tests/conftest.py](../tests/conftest.py) puts `src/` on `sys.path`. There is no CI; run the suite before
committing. To reset, delete `src/citygen/appdata/` (everything the app writes) and `build/`, `dist/` (packaging).

## Where things are

The two `step*_` files are the pipeline, one per tab; they only orchestrate. The algorithms are in `core/`, the
file formats and renderers they use in `tools/`.

| File                                                                                                                                                               | What it is                                                                                                                             |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- |
| [step1_extract.py](citygen/step1_extract.py)                                                                                                                       | **The Extract tab's run**: export each marked road piece and building as `.schem`, write `catalog.json`, render the contact sheets     |
| [step2_build.py](citygen/step2_build.py)                                                                                                                           | **The Build tab's run**: the city as one `.schem`, its render, and the exported world                                                  |
| [settings.py](citygen/settings.py)                                                                                                                                 | The algorithm's knobs (`Algo`), the bundled world's sample areas                                                                       |
| [paths.py](citygen/paths.py)                                                                                                                                       | Where the app keeps its data, and every output's path                                                                                  |
| **core/**                                                                                                                                                          |                                                                                                                                        |
| [road_network.py](citygen/core/road_network.py)                                                                                                                    | The road grid for a seed, and the road tile catalogue                                                                                  |
| [city_layout.py](citygen/core/city_layout.py)                                                                                                                      | Lots and building placement (`plan_city`), shared by preview and build                                                                 |
| [markers.py](citygen/core/markers.py)                                                                                                                              | Finding assets in a world by their marker blocks, and copying them out                                                                 |
| [road_pieces.py](citygen/core/road_pieces.py)                                                                                                                      | The extracted road pieces by kind: network tiles, fill props, the ground fill (`18`)                                                   |
| [assemble.py](citygen/core/assemble.py)                                                                                                                            | The city as one voxel grid: the road grid, seated buildings, lot fill                                                                  |
| [core/city_scene.py](citygen/core/city_scene.py)                                                                                                                   | The city as pictures of its pieces and where each goes, which the Build tab puts up while it builds ([shared/city.js](shared/city.js)) |
| **tools/**                                                                                                                                                         |                                                                                                                                        |
| [schem.py](citygen/tools/schem.py)                                                                                                                                 | Sponge v3 `.schem` read/write, tile rotation, the voxel grids tiles are stamped into                                                   |
| [catalog.py](citygen/tools/catalog.py)                                                                                                                             | The building catalog (`catalog.json`), its pieces, and a building assembled from them                                                  |
| [world_reader.py](citygen/tools/world_reader.py), [world_writer.py](citygen/tools/world_writer.py)                                                                 | A save's region folder and version (the stamp every output gets), and reading its blocks; write the exported world                     |
| [render_isometric.py](citygen/tools/render_isometric.py), [render_topdown.py](citygen/tools/render_topdown.py), [contact_sheet.py](citygen/tools/contact_sheet.py) | Isometric renders; the region map's top-down picture and its cache; labelled thumbnail grids                                           |
| [surface.py](citygen/tools/surface.py), [legacy_blocks.py](citygen/tools/legacy_blocks.py)                                                                         | A chunk's surface colours straight from its NBT bytes, for the region map; the numbered blocks before MC 1.13                          |
| [blocks.py](citygen/tools/blocks.py)                                                                                                                               | Block-state strings (`name[prop=val]`), air, and each block's render colour                                                            |
| [data/](citygen/data)                                                                                                                                              | What ships: the sample world (`default_world/`), the block colours (`color_render.csv`)                                                |
| [gui/](citygen/gui)                                                                                                                                                | The app: a native window (WebView2, through pywebview) showing the page in `gui/static/`                                               |

`src/` holds three things. The app: the `citygen` package, with `citygen/application.pyw`, its way in. The website,
not part of the app: `site/`, its two pages and all they use. And what both use: `shared/` (`app-icon.svg`, `cloud.svg`, `tokens.css`, the
colours, and `city.js`, how a city goes up piece by piece; the app's local server serves it at `/shared/`, and the release build bundles it beside the package). Only
`site/` and `shared/` go on the web; `site/planner.js` mirrors `core/` and has to change with it ([how](../releasing/RELEASING.md#update-the-landing-page)).

In `gui/`: `app.py` opens the window; `bridge.py` is every call the page makes; `extract_tab.py` and `build_tab.py`
are the tabs, each starting its run on a background thread through `session.py`'s `Runner`; `form.py` is the algorithm
form; `server.py` serves the page and the images; `files.py` is
saved settings and cleanup. The page itself: `index.html`, `app.js` (the tabs, wired to the bridge: what can be used and what's done is all drawn by its `draw()`), `dom.js` (finding and making elements), `i18n/` (every
word it shows, one file per language), `text.js` (the languages, and how words reach the page), `progress/steps.js` (where each run's progress puts its bar), `app.css` (the app's fonts and sizes, then the window;
its colours are `../shared/tokens.css`, and the title bar reads three of them), and one folder per part:
`viewer/`, `progress/`, `form/`, `region/`, `worlds/`.

## How a run works

The two `step*_` modules are the pipeline: each tab calls its module's `run`, which takes the tab's settings and reports
`progress(step, completed, total[, detail])` by step code; the bridge passes each report to the page as it comes,
[progress/steps.js](citygen/gui/static/progress/steps.js) gives each step a hand-tuned weight on the bar, and the
language files name the bar's segments by the same codes (`TEXT.segments`).

| Tab | Runs | Steps |
|---|---|---|
| Extract | `step1_extract.run(save, areas, progress)` | `scan_roads`, `road_pieces`, `road_sheet`, then the same for the houses and the landmarks |
| Build | `step2_build.run(seed, algo, save, progress, planned, known)` | `construct` (eight steps, `step2_build.CONSTRUCT_STEPS`), `render`, `world` |

Every run reads and writes `appdata/`, so runs go one at a time. Build stays disabled until extraction's three contact
sheets exist. Each launch, and each change of source world, clears `appdata/` except the exported worlds and the saved
settings, and, at a launch, the extracted pieces if extracting again would make the same (`extraction_is_current`), so assets from one world never leak into another's city.

Python owns the state; the page draws it and words it. Python answers with facts and short codes
(`{"code": "running"}`), and every word on screen is in [gui/static/i18n/](citygen/gui/static/i18n). A run tells the page `progress`, `done`, `failed`
and `finished`, plus `piece` and `scene` for what there is to show on the way, through `citygen.receive(event, payload)`.
`bridge.py` imports nothing from pywebview, so `tests/test_gui_web.py` drives it without a window.

The app opens in the language picked in its header, or until one is picked, the system's if it has it, else English.
`index.html` holds keys, not words (`data-text="page.world.browse"`), and `translate()` in `text.js` fills them in, again
whenever the language changes; a change happens in place, so the pictures and any run under way stay. An error the user
can act on is a `citygen.errors.RunFailure`, whose code the language files word (`TEXT.failures`). Any other error's
own text, always English, is shown as it is.

## How the city is made

**One unit.** `1 fine cell = 9 blocks` (`CELL`). Buildings snap to fine cells; small roads are 1
cell wide, big roads 2.

**Roads.** Two Manhattan networks overlaid: big roads on a coarse grid (one coarse cell is 2x2 fine cells), small
roads on the fine grid; where a small road crosses a big one, a mixed 1x2 tile. Two rules hold by construction and the
tile art relies on them: a small road never lies inside a big road except as a crossing, and never runs alongside one.

**Placement.** Road cells are forbidden; the rest flood-fills into lots. Landmarks (type 2) go first, on big-road
frontage, each at most once per city and `landmark_spacing` apart; then ordinary buildings (type 1) on all frontage,
each picked at random among the `type1_top_fit_choices` best fits. Everything is deterministic for a seed: placement, stack
heights and fill props each draw from their own stream (`core/city_layout.py`), so new randomness needs a new stream, or every
existing seed changes.

**One ground plane.** Every road, building and fill tile is seated so its emerald marker lines up with the shared
ground; that's why an asset without an emerald is skipped. Block-entity NBT (signs, chests, banners) travels verbatim
from extraction to export, its position turning with its tile.

## In-world asset conventions

Each asset is a cuboid between a **gold** block at its bottom south-east corner and a **diamond** at its top north-west
one, with an **emerald** beside the gold at ground level. An asset with malformed markers is skipped, not repaired.

**Roads and fill props**, inside the road area: one cuboid each, named by the sign one block above the emerald (e.g.
`02_big_2x2_I`). The first two characters decide what it is:

| Prefix | Meaning |
|---|---|
| `01`–`05` | big 2x2 tiles (`BIG_TILES` in core/road_network.py) |
| `06`–`10` | small 1x1 tiles (`SMALL_TILES`) |
| `11`–`14` | mixed 1x2 crossings (`MIXED_TILES`) |
| `18` | the empty-lot ground fill, required |
| any other, name contains `fill` | a 9x9 fill prop with its own ground, one per empty lot cell |

**Buildings**, inside the house area (type 1, repeatable) and the landmark area (type 2, once per city): one cuboid is
a `whole` building; three stacked cuboids with the same footprint are `bottom`/`middle`/`top`, the middle repeating to
vary height. A sign above the emerald may say `stack: n` or `stack: min-max` (default `1`).

![One-layer convention](site/photos/mark-one.webp)
![Three-layer convention](site/photos/mark-three.webp)

`appdata/extract/buildings/catalog.json` is the catalog everything after extraction places from
([tools/catalog.py](citygen/tools/catalog.py)). Keys are `"001"`, `"002"`, …; each entry has `type` (1 or 2), `size`
(`[width, depth]`), `ground_offset` (the emerald's height in the asset), `pieces` (each piece's height) and,
stacked buildings only, `stack` (`[min, max]`).

## Versions and data

**Forward-only.** Block strings are copied straight from the source world, so every output is stamped with the source
world's own `DataVersion`, clamped up to MC 26.1.2 (`HARD_FLOOR_DATA_VERSION`): a schematic can be upgraded into a
newer world, never down. Every stamp is inside Sponge v3, so `tools/schem.py` is v3-only. The Extract tab's target version
only shows where the output can go; it changes nothing.

**Where the data goes.** `appdata/` has a folder for what each step makes, `extract/` and `build/`, and `worlds/`, the
exported worlds, which nothing clears. In a checkout it is `src/citygen/appdata/`, which git ignores; beside the exe in a portable build when that's
writable; else in the per-user data folder (`%LOCALAPPDATA%\MC CityGen` on Windows), or the package's real folder for
the Store build. The bundled files are read from `src/` or PyInstaller's unpack folder (`paths.RESOURCE_ROOT`).

## How to…

**Add a knob.** Add a field to `Algo` in [settings.py](citygen/settings.py) (an `int`, or a `frozenset[str]`), and read
it from the `algo` argument, never from `ALGO`. To show it, add it to one of the `GROUPS` in
[gui/form.py](citygen/gui/form.py), with its slider's range (or `None` for a set, typed as text), and give it a label
and tip in `form.knobs` in every language file. The form is built from `form_spec`, so there's no HTML to change.

**Add a road tile.** Add `(ports, "NN_<name>")` to `BIG_TILES`, `SMALL_TILES` or `MIXED_TILES` in
[core/road_network.py](citygen/core/road_network.py) with a new prefix, ports in the unrotated orientation, and author the
matching asset in the world. Pieces are matched to tiles by prefix alone.

**Add a step to a run.** Report it with a new code from the run, give the code a weight in `weights` and, where steps are grouped, a segment in
`segments` in [progress/steps.js](citygen/gui/static/progress/steps.js), and name the segment in `segments` in every language file.

**Add a language.** Copy [gui/static/i18n/en.json](citygen/gui/static/i18n/en.json) to `<code>.json`, translate its values
and keep each `{placeholder}`, add the language to `LANGUAGES` in `text.js`, and to `Resources` in
[packaging/AppxManifest.xml](../packaging/AppxManifest.xml). `tests/test_gui_web.py` checks each file has every key and
placeholder. If its labels run long, give it the wider `--form-label` at the top of `app.css`; if Segoe UI lacks its script, name
a font there too.

**Re-tune a progress bar.** Time a run's steps and set the weights in `RUN_STEPS` in proportion; each tab's weights only
matter relative to each other.

**Refresh the block colours.** When MC gains blocks, run
`python packaging/color_render_update.py [--version 26.4.1]`: it downloads the client JAR into `build/` and
rewrites `src/citygen/data/color_render.csv`. `--vivid-only` re-derives the saturated colours without downloading.

Releases, the installer and the Store package are in the [release guide](../releasing/RELEASING.md).
