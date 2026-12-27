# Releasing — Windows builds

How the source tree becomes the two end-user deliverables — a Windows installer
for GitHub Releases and an MSIX package for the Microsoft Store — built by
[packaging/](../packaging). Nothing in `packaging/` ships inside the app.

← Back to the [source architecture overview](../src/README.md).

## How-to guides

### Cut a release

1. Freeze the scope. Do not mix feature work into the release build pass.
2. Choose the release tag. The git tag is the release version of record; bump
   the other places that spell the version out to match:
   - `version` in [pyproject.toml](../pyproject.toml) — the build script
     passes it to the installer as `AppVersion`
   - nothing in the root [README.md](../README.md): its download badge
     carries no version and links to `releases/latest`
3. Update [CHANGELOG.md](CHANGELOG.md) with the release date and
   the final changes, and add `releasing/release-notes/RELEASE_NOTES_<version>.md`.
4. Run the test suite:

   ```bash
   python -m pytest -q
   ```

   Use pytest, not `unittest discover`: [tests/conftest.py](../tests/conftest.py)
   puts `src/` on `sys.path`, and only pytest loads it.
5. Build the release artifacts (see [Build prerequisites](#build-prerequisites)):

   ```bash
   python packaging/build_windows_release.py --clean
   ```

6. Confirm `dist/` holds only the installer (see [release artifacts](#release-artifacts)),
   and that the tracked derived files are current. The build has already rewritten
   the bundled world's `icon.png`; rerun the other generators listed in
   [.gitattributes](../.gitattributes), then expect `git status` to show no
   changes:

   ```bash
   python packaging/color_render_update.py --version 26.4.1
   python promo/generator/render.py
   python promo/generator/landing_page.py
   git status --short
   ```

   A change means a source moved without its generator being rerun: commit the
   regenerated file. A re-rendered image that differs but looks identical is
   anti-aliasing; restore the committed one.
7. Install the installer on a non-dev machine or a clean VM and smoke-test the
   real user flow:
   - first launch succeeds, with no unexpected dependency prompts
   - the Extract tab accepts a world path and extraction completes
   - Build shows a city at once, and Preview another
   - Build completes: city `.schem`, isometric render, and exported world
   - generated files land in the expected `appdata/` folders; the exported
     world appears under `appdata/worlds/` and Open world shows it
   - the exported world loads in MC with the player standing on the city
   - uninstall works cleanly
8. Tag the release in git only after the installer has been verified.
9. Publish the installer as the GitHub release.

### Build a standalone exe for testing

```bash
python packaging/build_windows_release.py --clean --include-standalone
```

This additionally writes `dist/MC CityGen.exe`. It is for
testing only; do not publish it.

### Build the Microsoft Store package

The Store takes an MSIX package and signs it itself, so no code-signing
certificate is needed. The MSIX is uploaded to Partner Center, not published
with the GitHub release.

1. One time: copy the three values from Partner Center > the app > Product
   identity into `MSIX_IDENTITY_NAME`, `MSIX_PUBLISHER`, and
   `MSIX_PUBLISHER_DISPLAY_NAME` in
   [build_windows_release.py](../packaging/build_windows_release.py).
2. Build:

   ```bash
   python packaging/build_windows_release.py --clean --msix
   ```

   This additionally writes `dist/MC CityGen.msix`.
3. Smoke-test the packaged app before uploading. With Developer Mode on,
   register the unpacked layout instead of installing the unsigned MSIX:

   ```powershell
   Add-AppxPackage -Register "build\packaging\msix\AppxManifest.xml"
   ```

   Run the same checks as the installer smoke test. Generated files should land
   under `%LOCALAPPDATA%\Packages\<package family name>\LocalCache\Local\MC CityGen\`,
   and the saves folder should open in Explorer. Remove it afterwards with
   `Get-AppxPackage chengmarc.167357377D6E6 | Remove-AppxPackage`.
4. Upload the `.msix` in a new Partner Center submission. If the app's look or
   words, or the pictures in `promo/pics/`, changed, re-render the listing images
   first (below).

### Fill in the Partner Center submission

[`promo/listing/microsoft.md`](../promo/listing/microsoft.md) has every field in
Partner Center's order. What's translated is on a page per language, such as
[`localization/en.md`](../promo/listing/localization/en.md), and the images are in
`promo/out/store/microsoft-store/`, a folder per language.

### Re-render the listing images

```bash
python promo/generator/render.py   # about 3 minutes, and 40 seconds more to rebuild the cities
```

Two cities make the four screenshots: `promo` (1, and the pieces on 3 and 4) and `styles` (2).
The landing page uses `promo` too, and a third, `town`.
`promo/generator/scenes.json` keeps each as its seed and whatever differs from a fresh
install, and `replay_scenes.py` builds them again, pixel for pixel, without the app and
without exporting a world. To change one, build the city you want in the app, then run
`python promo/generator/record_scene.py <name>` before reopening the app or
previewing again. Then run `replay_scenes.py`, as after any change to the pipeline.

`render.py` keeps the cities' pictures in `build/scenes/`, and rebuilds them only if
they're missing. That needs the app closed, as it clears `appdata/`, and it refuses otherwise.
It shoots the app's real page in each language over those pictures, with
Microsoft Edge in headless mode (`capture_windows.py`), then draws each language's images
in `promo/out/store/microsoft-store/<code>/` from `promo/generator/logo.html` (box art, poster art, tile icon) and
`promo/generator/shots.html` (the screenshots). Git keeps none of these, only
`scenes.json` and the English screenshots, which this command also saves into `src/site/screenshots/`, as JPEG at
1600 x 900: the README shows the first, and it's the site's link preview. Change the captions in
`promo/generator/captions.js`, and the matching claims in
`promo/listing/localization/` with them.

The same command draws the images uploaded by hand elsewhere, which git doesn't keep either:
`promo/out/social-preview.png` (from `social.html`; upload it again in the repo's
Settings → Social preview when it changes) and `promo/out/portfolio.png` (from
`portfolio.html`, a square tile for a job profile's portfolio). `--no-store` draws just those
and `src/site/app-icon.png`, in a few seconds, without the app's window.

### Update the landing page

[citygen.chengmarc.com](https://citygen.chengmarc.com/) is [`src/site/`](../src/site), with its two pages, `index.html` and
`tutorial.html`, and [`src/shared/`](../src/shared), built into `dist/site/` by
[`packaging/build_site.py`](../packaging/build_site.py): both pages once in English and once in each of the app's other
languages (`/zh-CN/`, `/es/`, `/ja/`, `/de/`, `/fr/`, `/pt-BR/`, `/ru/`), with a sitemap. The English is the pages' own;
the other languages' words are in `src/site/i18n.json` and, the tutorial's, `i18n-tutorial.json`, by the keys the page names (`data-i18n` and the like). After
changing any words on the page, change them there too: the build stops if a language lacks one. With the repo connected
to Workers Builds, a push to main builds and publishes it ([`wrangler.jsonc`](../wrangler.jsonc)). To see it first,
build it and serve it, since a page opened as a file can't load its script:

```bash
python packaging/build_site.py
python -m http.server -d dist/site   # then open http://localhost:8000 (and /ja/ and the rest)
```

| File | What it is |
|---|---|
| `src/site/index.html`, `tutorial.html` | the two pages, in English; their links are to where the build puts the files. The row along the top is `index.html`'s, on both |
| `src/site/site.css`, `site.js` | the page's look, and everything on it that moves |
| `src/site/tutorial.css`, `langs.js` | what only the tutorial has, over `site.css`; the language menu on both pages |
| `src/site/i18n.json`, `i18n-tutorial.json` | the pages' words in the app's other languages |
| `src/site/screenshots/`, `app-icon.png` | the English screenshots and the icon, made by `promo/generator/render.py`; the first screenshot is the link preview |
| `src/site/badges/` | the download, Store and MC badges: SVG for the README and the page, PNG for posts elsewhere |
| `src/shared/app-icon.svg`, `cloud.svg` | the icon and the clouds in the sky, the app's own |
| `src/shared/tokens.css` | the colours and shadows, the app's own: the app's window loads the same file |
| `src/shared/city.js` | how a city goes up, the app's own too: the Build tab and both of the page's animations draw with it |
| `src/site/planner.js` | the app's city planner again, in JavaScript: the same seed gives the same city. The road tiles come from the app's table, in each set's `rendered/city-*.json` |
| `src/site/rendered/` | the building sets and pictures, made by `promo/generator/landing_page.py`; never edited by hand |
| `src/site/blocks/` | the marker blocks and the facing-south block, made by the same script, which leaves the folder standing |
| `src/site/photos/` | the in-game pictures from `promo/pics/`, made smaller by the same script |
| `src/site/fonts/` | Big Shoulders Display for headlines, Public Sans for the rest, each with its licence |

**The planner is written twice.** `planner.js` mirrors `road_network.py` and `city_layout.py` in `src/citygen/core/`, and
the lot fill in `assemble.py`. After changing how the app plans a city, change it too:
`tests/test_site_planner.py` compares the two over many seeds, and needs Node.js.

**The pieces are the app's.** After changing the sample world, the block colours, the isometric renderer or
`promo/pics/ingame*.png` or `type*.png`, make them again, with the app closed, and commit what changed:

```bash
python promo/generator/landing_page.py   # about a minute; it clears appdata/, like replay_scenes.py
```

### Update the pictures

No script makes `promo/pics/`; each picture was chosen and copied in by hand. The site's smaller copies of them are in
`src/site/photos/`, which the READMEs show too.

| `promo/pics/` | Where they came from | Who uses them |
|---|---|---|
| `modern_iso.png`, `medieval_iso.png` | the build: `appdata/build/renders/seed_<n>.png` | the README; the modern one, `promo/generator/` too |
| `base.png` | an in-game screenshot | `promo/generator/`, so re-render the listing images (above) if it changes |
| `ingame*.png` | in-game screenshots | the landing page and the README (1 and 3), as `src/site/photos/` |
| `type1.png`, `type2.png` | in-game screenshots, annotated with the marker blocks | the tutorial and `src/README.md`, as `src/site/photos/mark-*.webp` |

**For a post elsewhere**, such as on a forum, link the pictures from the site: everything in `src/site/` is at
`https://citygen.chengmarc.com/site/`, such as `site/app-icon.png`, `site/badges/badge-download.png`,
`site/screenshots/screenshot-1-promo.jpg` and `site/photos/ingame1.webp`. The badges are there as PNG too, for places
that can't show SVG.

## Explanation

**Why only `dist/` is published.** `dist/` holds only what ships: the installer, and in a
folder per language the images uploaded to the Store. Everything
on the way (PyInstaller's app folder and work files in `build/packaging/portable/`
and `build/packaging/onefile/`, the MSIX layout, the rendered icons) stays in
`build/packaging/`, and the script removes a standalone exe an earlier build
left in `dist/`, so a release upload is always the one installer.

**Why the app shows no version number.** The git tag is the single source of
truth for the release version. Packaging metadata (`pyproject.toml` version,
installer metadata) is kept intentional but is not treated as user-facing
branding.

**What gets bundled.** The PyInstaller command
(`base_pyinstaller_command`) starts from `src/citygen/application.pyw`, follows the
`citygen` package's imports, and adds four data sets: the page in
`citygen/gui/static` (its icons included), `citygen/data` (the sample world and
`color_render.csv`), the window icon `app-icon.ico`, and `src/shared/`, what the page
shares with the website. The root `README.md` is copied next to the app. A file the app loads at runtime that is not
in that list is missing from the release even though it works from a checkout.

**One icon source.** `src/shared/app-icon.svg` is the only icon anyone edits. The build
renders it to `build/packaging/app-icon.png` with headless Microsoft Edge, then
makes the Store package logos, `app-icon.ico` and the bundled world's 64 px
`icon.png` from that PNG; the `.ico` is both the installer's icon and the bundled
window icon. `promo/generator/render.py` draws the Store logos and
`src/site/app-icon.png` from the SVG itself. The world icon is the one rendered icon that is tracked, because the
app reads it from the source tree. It uses Edge because most
SVG renderers ignore the clip path that rounds the tile and the blur filters.
From a checkout, `python packaging/build_windows_release.py --icon-only` makes
just the PNG, the `.ico` and the world icon; the app then uses the `.ico` as its window icon.

**CPU only.** The build includes CPU `numba` acceleration for rendering; CUDA is
not required.

## Reference

### Release artifacts

| File | Published |
|---|---|
| `dist/MC CityGen-setup.exe` | yes |
| `dist/MC CityGen.exe` | no — only with `--include-standalone`, testing only |
| `dist/MC CityGen.msix` | no — only with `--msix`, uploaded to the Microsoft Store |

### Build prerequisites

- Windows; the build script exits on any other OS.
- Build dependencies: `python -m pip install .[build]` (adds PyInstaller).
- Microsoft Edge, which comes with Windows: it renders the app icon.
- [Inno Setup 6](https://jrsoftware.org/isinfo.php): `ISCC.exe` on `PATH` or in
  one of `%LOCALAPPDATA%\Programs\Inno Setup 6\`,
  `%ProgramFiles(x86)%\Inno Setup 6\`, `%ProgramFiles%\Inno Setup 6\`.
- For `--msix` only: `makeappx.exe`, from either the full
  [Windows SDK](https://developer.microsoft.com/windows/downloads/windows-sdk/)
  (on `PATH` or under `%ProgramFiles(x86)%\Windows Kits\10\bin\<version>\x64\`)
  or, much smaller (~22 MB), the
  [Microsoft.Windows.SDK.BuildTools](https://www.nuget.org/packages/Microsoft.Windows.SDK.BuildTools)
  NuGet package: download the `.nupkg`, rename it to `.zip`, and unzip it to
  `%LOCALAPPDATA%\MC CityGen Build\sdk-buildtools\`. No install or admin needed.

### Files

| File | Role |
|---|---|
| [build_windows_release.py](../packaging/build_windows_release.py) | Builds the app folder, the installer, an optional one-file exe, and the optional Store MSIX (`--clean`, `--include-standalone`, `--msix`) |
| [windows_installer.iss](../packaging/windows_installer.iss) | Inno Setup script; receives version and output directory from the build script |
| [AppxManifest.xml](../packaging/AppxManifest.xml) | MSIX manifest template; the build script fills in the Store identity and version |
| [promo/listing/microsoft.md](../promo/listing/microsoft.md) | What to enter in Partner Center, field by field in its order |
| [promo/listing/localization/](../promo/listing/localization/) | The Store listing's translated text, a page per language |
| [promo/listing/PRIVACY.md](../promo/listing/PRIVACY.md) | The privacy policy; its GitHub address is the listing's privacy policy URL |
| [promo/generator/render.py](../promo/generator/render.py) | Renders the listing's images into `promo/out/store/`, the social preview and the portfolio tile |
