# Changelog

All notable changes to this project should be documented in this file.

The format is based on Keep a Changelog, and versions should match the release version you publish.

## [Unreleased]

### Added

- roads come with the app, modern or medieval, so a city from your own world only takes buildings. Your own roads are an
  option, beside the areas on the Extract tab
- the region map takes several areas for the roads, the houses or the landmarks: each drag adds one, and its × removes
  it. Moving the map takes the middle button or Shift, was the plain drag. Houses or landmarks can be left without any,
  and with nothing chosen the map says what to do
- Extract says which road pieces are missing, was a `KeyError` when building, and says when it finds no buildings

### Changed

- a build is faster: the finished city goes straight to its picture and its world, was read back from its `.schem` twice
- the app lists its languages in the website's order: English, Spanish, French, Portuguese, German, Russian, Chinese, Japanese
- the version a city opens in is shown beside the world's, was a list of versions to pick from
- the region map's chunks pop in once, when the whole map is drawn, was strip by strip as it was drawn. Areas are chosen
  from then on
- a build always plans its city itself, was the preview's plan when nothing had changed: the same city either way
- Extract needs a house area or a landmark area, was both and a road area
- a failed extraction can't be built from
- the sheets of extracted pieces have 7 to 12 in a row, whichever leaves the fewest gaps, was always 10,
  and show whole in the smallest window where they can
- the sample world is laid out by style, the lowest nearest the spawn: a thatched village, a red-roof town, a brick old
  town and a new city, with the stadium and the cranes beside the roads. 24 small or unfinished buildings are gone, and a
  fresh install extracts the two modern styles, with the stadium and the cranes. Areas saved on the old sample world go back to its own
- the sample world, and so the cities made from it, no longer names the player who made it
- cities open in MC 26.1 and later, was 26.1.2: the sample world is a 26.1 world, and 26.1 is the oldest version an
  output is stamped with. 26.1 and 26.1.1 are among the versions
- the Store's images end with their language, such as `screenshot-1-fr.png`, so no two share a name
- `promo/generator/` has a folder for each place the images go, and `shared/` has the recorded cities too. Our maps and videos are
  listed in `promo/social/content.md`
- `promo/out/` has `store/`, with the social preview and the portfolio tile beside it. The posts' pictures and the signatures are
  drawn straight into `src/site/embedded/`
- `render.py` takes the places to draw, such as `render.py forums`, was `--no-store`
- `packaging/site_buildings.py` makes the website's buildings and blocks, was `promo/generator/landing_page.py`
- the website's pictures are in folders named for where they're seen: `assets/home-page/` and `assets/tutorial/`, were `photos/`, `readme/`,
  was `screenshots/`, and `assets/city-planner/`, was `rendered/`
- what other sites show, the posts' pictures, signatures, badges, README screenshots and icon, is in `src/site/embedded/`
- a file's place in `src/site/` is its web address, which started with `/site/` before.
- the website's scripts, styles and words are in `scripts/`, apart from its pictures
- the tutorial doesn't offer the sample world as a download: it says to build in a world of your own, and which road pieces
  it needs
- the website's city planner doesn't show its seed
- the tutorial is much shorter, and only asks for buildings: your own roads are an optional step
- the website's buildings, the recorded modern city and every picture made from them are from the new sample world.
  `modern-city.png` is the recorded city's render, was another one

### Removed

- `build_windows_release.py --include-standalone`, the one-file exe, which was never released
- the data folders for macOS and Linux, where the app was never installed

## [2.2.0] - 2026-12-27

### Added

- MC 26.3, 26.4 and 26.4.1 among the versions, and colours for the 143 blocks new since 26.1.2; beds are drawn in their
  own colours
- Browse lists the worlds on this PC, whichever launcher they're from, the last played first: it looks for the `saves`
  folders the game keeps them in, and remembers them. The sample world is at the top, and Other folder… opens the folder
  picker
- the city goes up on the Build tab while it's built: the land floats up, streets and all, and the buildings come down
  onto it, as far along as the build is, until the finished render takes its place
- a square portfolio tile, `promo/out/portfolio.png`, for a job profile's portfolio
- `promo/generator/render.py --no-store` draws just the social preview, the portfolio tile and `src/site/app-icon.png`,
  in a few seconds, without the app's window

### Changed

- `appdata/` is named after the two steps: `extract/`, `build/`, and `worlds/` for the exported worlds, which were in
  `05_world/saves/` and are moved. Run from a checkout, it is in `src/citygen/`, was at the repo root
- the tutorial, the Store listing and its screenshots show the two tabs, and no longer speak of choosing a seed, which
  the app has no field for
- the region map is drawn about 40 times faster: the surface is read straight from each chunk's bytes, in compiled code
  and on several threads, where whole chunks were parsed one by one; and a big world is no longer all held in memory
- the region map shows worlds of every version from MC 1.2 on, chunk by chunk, and finds the surface from the blocks
  themselves: chunks with no heightmap or a wrong one, as other tools make, were blank or in pieces, and one old or
  damaged chunk kept the whole map from showing. Empty region files far away no longer shrink the world to a speck
- Extract has one big picture with a switch, like Build: Roads, Houses and Landmarks, was two side by side with the
  houses and landmarks together. The switch shows once there are pieces to switch between
- extraction does the roads, then the houses, then the landmarks, and its bar has those three steps, was six, and says
  what it's doing on the way
- the Build bar starts at Buildings, was at Roads and Placement: a build goes on from the plan of the city on show,
  which it worked out again. The Extract bar shows as done when the pieces are kept
- no Reset buttons: the sample world, with its own areas, is in Browse's list
- another world can't be chosen while an extraction or a build is using this one
- Browse is a big button beside Extract, and the world's name is shown where its path was, to be typed
- the folder picker opens where the worlds are, was in the app's own folder, and finds the world from a folder above or
  inside it; choosing the world already in use no longer clears its areas and pieces
- the extracted pieces are kept between launches while the world, its areas and the app are the same, and the app opens
  on their city; they were cleared at every launch
- two tabs, Extract and Build, were three: Build shows the city of the settings at once, as a plan in black and white,
  its streets or the whole of it, and another at the press of Preview; Build then builds that one, and becomes Open
  world, where a Worlds button was
- Extract starts with one thing to do, on the sample world; Browse chooses a world of your own, and its three areas are
  below, with a link to the tutorial
- the Build bar keeps up with the build: placing the buildings and writing the world, most of the time it takes, report
  as they go, where the bar stood still at two thirds and then jumped to the end
- a shorter README, with Demo, Description, marking and License sections
- the Store listing and every designed image are in `promo/`, was `store-listing/`: the pages and `render.py` that draw
  them in `promo/generator/`, the listing's text in `promo/listing/`, and the images in `promo/out/`, by where each goes
- the Store's images are rendered into `promo/out/store/<code>/`, was `dist/<code>/`, so `dist/` holds only what ships
- nothing in `promo/out/` is kept in git: the Store's images, the social preview and the portfolio tile are made again
  by `render.py` whenever they're needed
- GitHub's social preview is `promo/out/social-preview.png`, was `docs/social-preview.png`, and shows the README's
  badges
- the privacy policy, whose address is the listing's privacy policy URL, is `promo/listing/PRIVACY.md`
- `src/` is split by who uses it: the app (`citygen/`, with its way in, `citygen/application.pyw`, was
  `src/application.pyw`), the website (`site/`), and what both use (`shared/`, with `app-icon.svg`). The colour tokens
  are `src/shared/tokens.css`, was `src/citygen/gui/static/tokens.css`, and the landing page loads them instead of
  keeping a copy; the app's fonts and sizes moved to the top of its `app.css`
- a big city going up is smoother: what has landed is no longer drawn again while something beside it falls
- how a city goes up is one file, `src/shared/city.js`, for the Build tab and the landing page, which each had their
  own; the landing page's road tiles come from the app's table, was a second copy in `planner.js`
- the code is about a sixth smaller, and makes the same pieces, cities, pictures and worlds: what nothing used is gone,
  what was written twice is written once, and what only its own file uses is marked private
- `catalog.json` no longer has each building's `origin`, which nothing read
- the block-colour generator is `packaging/color_render_update.py`, was in `src/citygen/data/`, and no longer ships in
  the app
- the website's links to Minecraft Forum and Planet Minecraft are in its footer, were in the row along the top, and its
  photos no longer push the page down as they load
- the README's pictures are the site's, in `src/site/photos/`, were larger ones in `docs/pics/`; the promo images'
  backdrop is `promo/generator/base.png`
- the icon, the PNG badges and the English screenshots are in `src/site/`, were in `docs/`, so any post can show them
  from citygen.chengmarc.com
- the changelog, the release guide (`README.md`) and the release notes (`release-notes/<version>.md`) are in
  `releasing/`, was `docs/`
- the Store listing's checklist is `promo/listing/microsoft.md`, was `SUBMISSION.md`: every field in Partner Center's
  order, and once what's the same in every language, which each language's page repeated
- the Store's screenshots are four, were five: a modern city and a medieval town on the Build tab, and the houses and
  the landmarks on the Extract tab

- the name on the website and GitHub is "MC CityGen - Minecraft City Generator"; the app and its Store listing keep to
  "MC", and the listing's website is citygen.chengmarc.com, was the GitHub repo

## [2.1.0] - 2026-10-31

### Added

- the app speaks Deutsch, Español, Français, Português (Brasil), Русский, 简体中文 and
  日本語 as well as English. It starts in the system's language if it has it, and a picker at the
  right of the header changes it at once, keeping the pictures and any run under way

### Changed

- "Modular City Generator", was "Procedural City Generator", in the app's
  description and the store listing's images
- the Store listing's text is one file per language in `store-listing/localization/`,
  and what's entered once for a submission is in `store-listing/SUBMISSION.md`, was
  `store-listing/LISTING.md`
- the Store images are rendered into `dist/<code>/`, one folder per language, was
  tracked in `store-listing/`. Git keeps only the README's three screenshots, in
  `docs/screenshots/`
- `store-listing/generator/render.py` also makes `docs/app-icon.png`

## [2.0.0] - 2026-10-25

### Changed

- the window is an HTML page in WebView2 (through pywebview), was Qt (PySide6).
  Same three tabs, settings and outputs; saved settings carry over. The release
  build no longer bundles Qt. Without the WebView2 Runtime, which comes with
  Windows 11 and most of Windows 10, the app opens its download page instead.
  `--qt-style` and `--no-custom-theme` are gone; `--debug` allows the page's
  developer tools
- a new look: the three tabs are numbered steps that check off as they're done;
  the big buttons share one green style, with each tab's settings and progress in one panel
  below the pictures; the pictures are labelled, with zoom buttons; Basic/Advanced
  Settings is More settings; the Build tab's Copy is Worlds
- contact sheets are transparent, was near-black, with dark labels outlined in
  white, so the road and building pieces sit on the window's sky
- the progress bar is the strip of ground along the window's bottom: the run's
  steps joined across it, grass growing over the dirt, each step's name inside
  it and the one under way saying what's happening and how far; Extract has a
  Reset beside it, back to the sample world and its areas
- everything the app writes, settings included, is in one `appdata/` folder, was
  `artifacts/` and `src/config/citygen.json`. The first launch moves an existing
  `artifacts/` folder and saved settings there; the uninstaller's "delete generated
  data" option removes both the new and the old folders
- the build writes only what ships to `dist/`: `MC CityGen-setup.exe`, and
  `MC CityGen.exe` and `MC CityGen.msix` when asked for, was `dist/release/` and
  `dist/store/`. PyInstaller's app folder and the other intermediates are in
  `build/packaging/`
- the Store listing is in `store-listing/`, was `store/`: the logos at its top, the
  screenshots in `desktop/`, and what renders them in `generator/`
- the block-colour generator is `src/citygen/data/color_render_update.py`, beside
  the `color_render.csv` it writes, was `tools/update_render_colors.py`; it downloads
  the MC client JAR into `build/`. The other repo scripts in `tools/` are gone
- release notes are in `docs/release-notes/`, was `docs/release/`
- a checkout runs with `pythonw src/application.pyw`, was at the repo root
- the source is one package, `src/citygen/`, was `config/`, `engine/`, `pipeline/`
  and `gui/`; its guide is `src/README.md`, was one per package. Same cities from
  the same seeds

## [1.3.0] - 2026-10-14

### Added

- the bundled world has a medieval set and five more landmarks, and the default
  extraction areas cover them
- the app icon as the save-list icon of the bundled world and every exported city

### Fixed

- a second extraction in the same session now builds with the newly extracted
  buildings, not the previous extraction's

### Changed

- new app icon, drawn from one source, `src/app-icon.svg`
- the app's look follows the icon: a sky-blue tab row and title bar, grass-green
  buttons, a dirt-brown progress bar, a sky behind the renders, and a blue map
  selection
- renders use more vivid block colours
- renamed to MC CityGen, and the game is called MC throughout the app, its files and
  its docs. Settings and outputs now live in `%LOCALAPPDATA%\MC CityGen`; a
  previous install's `%LOCALAPPDATA%\Minecraft CityGen` folder is left in place
- the installer is `MC CityGen-setup.exe`, and the Python package `mc-city-generator`

### Removed

- the command line: `python src/pipeline/stages.py`, the per-step scripts, the
  `MC_CITY_*` environment overrides and `citygen-doctor`. The app is the way in
- files nothing showed: `appdata/02_builds/buildings.gif`, the preview's stand-in
  tiles in `appdata/03_preview/roads/` and `builds/` and their contact sheets, and
  `appdata/progress_timings.json`
- the portable Windows zip: GitHub Releases has the installer only, and the
  Microsoft Store has the MSIX
- migration of 0.1.0 saved settings; settings saved by 1.x load as before

## [1.2.1] - 2026-09-28

### Added

- `--msix` build option that packages the portable app as an MSIX for the
  Microsoft Store (the Store signs it, so no code-signing certificate is needed)

### Fixed

- the frozen app no longer mistakes a read-only install folder (Program Files,
  or the MSIX install location) for a writable one; `os.access` ignores folder
  permissions on Windows, so it now probes with a real temp file
- the Store (MSIX) build keeps its data in its real package folder, so the
  exported-worlds folder opens in Explorer instead of pointing at a virtualized
  path that only the app can see

### Changed

- new app icon
- README download and MC badges are local SVGs instead of shields.io

## [1.2.0] - 2026-09-19

### Changed

- the Stage 3 preview and the Stage 4 build now share one placement entry
  point with the same seeded random streams, so a preview and the city built
  from the same seed always agree; odd grid sizes round down to even in both
- the GUI passes generation settings to each stage as arguments instead of
  `MC_CITY_*` environment overrides, and extraction opens the world per run
  rather than caching it for the life of the process
- Stage 4 render renders only the requested seed instead of every `.schem`
  already on disk
- restructured the source, engine, pipeline, GUI, and config READMEs, and moved
  the release runbook to `docs/RELEASING.md`
- consolidated ownership of block states, artifact paths, road tiles, and city
  voxel composition, with module dependency rules now enforced by tests

### Fixed

- the first extraction no longer stalls near 6%: the GUI compiles the `numba`
  isometric renderer in the background at launch, and the build-render
  progress bar now tracks the showcase GIF so it reaches 100% when the contact
  sheets are ready
- the road contact sheet no longer cuts off fill props
- `cave_air` and `void_air` are treated as air and no longer copied into city
  grids
- derived preview road tiles draw their edges in a fixed N/S/E/W order, so
  mixed tiles render identically from run to run

### Removed

- dead code paths: unused ground detection, no-op placement rule hooks, GUI
  pass-through wrappers, region env serializers, the world writer's standalone
  CLI (use `pipeline.stages world`), and parameters no caller overrides

## [1.1.0] - 2026-09-15

### Added

- building layer count is now decoupled from placement type: one-layer and
  three-layer assets can be used as either repeatable type-1 buildings or unique
  type-2 landmarks
- a refreshed MC CityGen brand pass, including the new app icon, README
  badge/download links, and organized screenshot/GIF gallery assets
- a Control tab for centralized generation settings and preview defaults reset
  controls
- building render GIFs and expanded built-in modern/medieval asset showcase
  documentation

### Changed

- simplified the pipeline and GUI orchestration around shared stage services,
  preview stages, rendering helpers, and centralized progress reporting
- updated the bundled default world and extraction marker workflow to support
  the independent building type/layer authoring flow
- made `numba` a required rendering dependency so packaged builds use the
  accelerated renderer path consistently
- refined GUI theming, action controls, export naming, preview seed
  randomization, and user-facing documentation
- reorganized release notes under `docs/release/` and tightened the release
  checklist around publishing only curated installer and portable artifacts

### Fixed

- Windows release bundles now explicitly include the numbered pipeline stage
  modules, so frozen extraction can import `pipeline.01_roads` and the other
  stage packages at runtime
- optimized top-down preview generation with heightmap-backed world reads
- removed stale package `__init__` files, legacy configuration modules, and
  unused tool/test surfaces left over from older pipeline layouts
- cleaned up README image paths and release download links after the
  `doubletrends` repository move

## [1.0.1] - 2026-08-24

### Added

- the bundled default world now includes the road-region fill asset `18`, the
  marker-authored column pattern used to fill empty non-road, non-building
  ground in production outputs

### Changed

- the city **simulation preview** is back to the flat gray lot fill; asset `18`
  is production-only and is no longer sampled into the preview PNG

### Fixed

- the dedicated road-region ground-fill asset now repeats across empty lot
  columns instead of being pasted only once per 9x9 cell
- asset `18` now seats through the same extracted `ground_offset` path as every
  other marker-authored asset, using the shared `_seat_y(ground_y, offset)`
  contract
- ground fill now skips any lot cell already occupied by a self-contained
  `15`/`16`/`17` filler prop, so the prop's authored ground is not overwritten
- after browsing to a different world, the Extraction tab now preserves the road
  and building contact-sheet paths so successful extraction reloads the asset
  sheets correctly

## [1.0.0] - 2026-08-25

The world-export milestone. Alongside the WorldEdit-ready `.schem`, MC CityGen now
exports the finished city as a standalone, ready-to-play MC world, so a
city can be explored in-game with no mods.

### Added

- **standalone world export** — the finished city can be exported as a
  ready-to-play MC world (`artifacts/saves/seed_<n>_world/`) with the
  city centred on the world origin and the player spawned on solid ground, so it
  can be walked around in-game with no WorldEdit required. Exposed as pipeline
  stage 5 (`pipeline/05_world`) and run automatically by the Generation tab
- block entities are now preserved through extraction and city assembly: signs
  (text), banners, chests/barrels (contents), beds, furnaces, skulls, etc. keep
  their NBT in the output schematic instead of pasting as empty blocks. Positions
  follow their blocks through rotation, stacking, and composition, and the NBT is
  upgraded forward by WorldEdit's DataFixer like block ids (source-stamped)

### Changed

- the **Render** tab is now **Generation** and its button is **Generate**; a
  single click runs construct → render → world, and the output action is now
  **Copy World**, which opens `artifacts/saves/`
- world export now treats the selected source save as the template: it copies the
  save, replaces the copied overworld region files with generated city chunks,
  and preserves the source world's native save/worldgen structure
- launching the app and switching worlds now share one artifact wipe that clears
  everything under `artifacts/` except exported worlds (`saves/`), so both start
  from the same clean slate
- extraction no longer blanks signs to air; the gold/diamond/emerald authoring
  markers live outside the extracted cuboid, so in-cuboid signs are real content
- both extractors now force grown leaves to `persistent=true` so exported
  canopies (cherry especially) do not decay after a paste
- the render palette now colours the pre-rename `minecraft:grass` and
  `minecraft:chain` ids (present in older-world exports) by aliasing them to
  `short_grass`/`iron_chain`; `update_render_colors.py` re-adds these aliases on
  regeneration
- committed to forward-only version compatibility: the export target is always
  the source world's version or newer, so WorldEdit's forward upgrade covers
  every block and no backward-compat machinery is needed
- output schematics are now always stamped with the **source** world's
  `DataVersion` so WorldEdit's DataFixer upgrades them forward on paste; the
  Target Version selector is informational only and no longer changes the stamp

### Fixed

- world export now rejects missing explicit source-world paths instead of
  silently falling back to the bundled default world
- world export now rejects overlapping source/output directories before deleting
  the output folder
- region-directory discovery now prefers candidates that contain `.mca` files,
  avoiding empty `region/` folders when a nested overworld region directory is
  the real save data
- picking a target version newer than the source no longer stamps the schematic
  with that newer version (which skipped the DataFixer and holed out blocks
  renamed since the source, e.g. `grass` → `short_grass`)

### Removed

- the block-rename/downgrade path (`downgrade_block`, `BLOCK_RENAMES`), the
  per-block minimum-version map, and the `compatibility_report` "missing block"
  warnings across the GUI and pipeline — all unreachable under forward-only
  targeting
- `src/config/block_versions.json` and the block-registry half of the refresh
  tool; `tools/update_block_versions.py` is now `tools/update_mc_versions.py`,
  a release-table scrape that no longer needs a Java runtime or the vanilla
  data generator

## [0.4.1] - 2026-08-20

This is a patch release for the extracted-asset ground offset refactor. Building
placement already read the authored `ground_offset`; this release extends that
same offset path to roads and fill props so every marker-authored asset seats
from extracted metadata instead of assuming a hard-coded flush origin.

### Changed

- road and fill schematics now persist their authored ground offset in the
  Sponge `Offset` field during extraction
- the road-grid build preserves that shared road offset when exporting the
  combined grid schematic

### Fixed

- city construction no longer hard-codes `0` as the seating offset for roads
  and trees; both now read the extracted asset offset
- rotated fill props retain their authored ground offset instead of dropping
  back to a flush placement assumption

### Upgrade notes

- re-run road extraction before rebuilding grid or city outputs, otherwise
  previously exported road/fill schematics will still carry the old zero offset

## [0.4.0] - 2026-08-21

This release fills the empty space between roads and buildings with scatter props
(trees in the bundled world) and unifies road extraction with the building
marker convention.

### Added

- fill props: a set of self-contained one-cell (9x9) assets that carry their own
  ground and are dropped into every empty non-road lot cell of the generated
  city, chosen at random and randomly rotated (the bundled world ships three
  trees: `15_fill_1x1_A`/`B`/`C`)
- the top-down simulation preview draws matching fill-prop tiles into the same
  empty cells with the same seed, so the preview lines up with the built city
- `engine/marker_extract.py`: the shared wool-boundary + gold/diamond/emerald
  cuboid extraction now used by both the road/fill and building extractors

### Changed

- road extraction now uses the exact same marker convention and geometry pass as
  buildings (author road tiles like a type-1 build: wool boundary +
  gold/diamond/emerald + a name sign); the bespoke surface-scan / wool-strip /
  Y-extent road detection is gone
- the default empty-lot ground fill is now `smooth_stone_slab[type=bottom]`
  instead of a full `smooth_stone` block

### Fixed

- tall road and fill assets are no longer truncated to the `ROAD_BOX` Y span —
  the marker cuboid (gold→diamond) is captured in full
- fill props seat flush with the lot surface instead of hovering one block above
  it, and the flat ground fill no longer pokes a block up through a prop's cell

## [0.3.5] - 2026-08-20

This release overhauls the extraction region selector's world preview.

### Changed

- the region-selector preview is now a true top-down surface map (topmost block per column) built from each chunk's `WORLD_SURFACE` heightmap, instead of a thin altitude slice tied to the selection's Y bounds
- it renders one pixel per block (full resolution); ungenerated columns show a neutral background instead of fake grass
- removed the drop shadows from the region-selector dialog buttons (the extraction "Pick" button keeps its shadow)

### Performance

- region `.mca` files are read once and cached, so all chunks in a region share a single read
- per-chunk colour mapping is vectorized with NumPy; larger worlds are point-sampled from the same heightmaps

### Added

- `World.surface_heightmap` and `World.top_solid_block` in the Anvil reader, with tests

## [0.3.0] - 2026-08-20

This release follows up the Tkinter-to-Qt migration with a structural cleanup of
the GUI layer and surrounding tooling.

### Changed

- split the monolithic `gui/qt_app.py` into focused modules (`theme`, `workers`, `widgets`, `region_dialog`, `tabs`, `app`) and flattened the Qt image-viewer factory into module-level classes with a direct PySide6 import
- gave `QtImageViewer` a public overlay API so the region-selector dialog no longer reaches into private members
- replaced string-matched error handling with typed `SeedError`/`ConfigError`, and the hand-rolled argument loop with `argparse` (adds `--help` and a real `--no-custom-theme` flag)
- centralized the brand palette and the label-to-value selector mapping, and made the button-icon helper idempotent
- moved `clear_cache.py` into `tools/` and expanded it to also clear `build/`, `dist/`, `*.egg-info/`, `.pytest_cache/`, and the startup error log
- deduplicated `numba` across the `speed`/`build` dependency extras

### Removed

- removed the WorldEdit auto-copy step and the `MC_CITY_WORLDEDIT_SCHEM` override; the final city schematic is still written to `artifacts/city/production/` as a WorldEdit-ready `.schem`
- deleted dead code left over from the Tkinter era (unused arguments, duplicated helpers, stale flags, and unreachable region/format branches)

### Fixed

- replaced the deprecated `QFontDatabase()` instance call with the static form
- corrected stale “Tkinter” references in entry-point docstrings and comments

### Added

- headless GUI unit tests covering argument parsing, style configuration, and widget value round-trips

## [0.2.1] - 2026-08-20

This is a hot-fix release for the Windows installer build. There are no changes
to application code or generated output.

### Fixed

- fixed the frozen Windows build failing to start with `invalid command name "::msgcat::mcmset"`: the PyInstaller Tcl/Tk hook now bundles the Tcl 8.x module tree (`tcl8/`), which contains `msgcat` and other `.tm` packages that ship alongside — not inside — the `tcl8.6/` script directory. `ttkbootstrap`'s localization requires msgcat 1.6+ at startup.

## [0.2.0] - 2026-08-20

This is an internal refactor and maintenance release. There are no intended
changes to generated output: the city constructor was verified to produce
byte-identical results (decoded) against the previous implementation.

### Changed

- reorganized the monolithic GUI widgets module into focused submodules (image viewer, region-selector dialog, buttons/sliders, tooltip, progress, extraction panel, config frame) and extracted a shared pan/zoom base for the two viewers
- decomposed the city constructor into named stages and renamed terse identifiers, including the `Tile` dimension fields, for readability
- standardized path construction on `pathlib`, applied `from __future__ import annotations` uniformly, replaced initial-only aliased imports with explicit names, and unified the logger call contract to a single string
- replaced the mutable theme module globals with a single theme object
- made the per-user data directory platform-aware (macOS and Linux conventions) instead of Windows-only
- added upper version bounds to declared dependencies
- documented the pipeline environment-override and module-reload invariant

### Fixed

- narrowed overly broad exception handlers that could mask real failures, while keeping the intended top-level and worker error boundaries
- corrected stale file references and machine-specific absolute links in `docs/TECHNICAL.md`

## [0.1.0] - 2026-08-19

### Added

- installable project metadata and command entry points for the GUI and environment doctor
- a bundled default MC world that ships with the app
- Windows installer build pipeline with PyInstaller, Inno Setup, and local packaging hooks for Tcl/Tk
- installer-only release flow with a documented Windows release command
- release support docs in `README.md`, plus this changelog and `RELEASING.md`
- regression tests for path discovery and isometric renderer fallback behavior

### Changed

- hard-coded machine-specific default paths were replaced with bundled defaults and explicit environment overrides
- frozen builds now package Tcl/Tk explicitly instead of relying on PyInstaller's broken auto-detection on this Python install
- the isometric renderer now works without `numba`, while using CPU `numba` acceleration when it is available
- release artifacts are now published to `dist/release`, with `MC CityGen-setup.exe` as the primary deliverable

### Fixed

- missing runtime dependencies in project metadata
- Windows-only output-folder behavior replaced with a cross-platform helper
- clearer extraction errors when the configured world path is missing
- packaged app startup failure caused by missing `tkinter` in the frozen build
