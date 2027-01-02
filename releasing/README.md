# Releasing

Two packages, both built by [packaging/build_windows_release.py](../packaging/build_windows_release.py): an installer for
GitHub Releases and an MSIX for the Microsoft Store. The website is separate: a push to main publishes it.

## Cut a release

1. Set `version` in [pyproject.toml](../pyproject.toml), date the section in [CHANGELOG.md](CHANGELOG.md), and add
   `release-notes/<version>.md`.
2. Test and build:

   ```bash
   python -m pytest -q
   python packaging/build_windows_release.py --clean --msix
   ```

3. Rerun the generators in [.gitattributes](../.gitattributes), and commit what changed. An image that differs but looks
   the same is only anti-aliasing: restore it.
4. Try the installer on a clean machine: it installs and starts, Extract and Build finish, Open world shows the world, it
   loads in MC with the player standing on the city, and it uninstalls.
5. Try the Store package the same way, with Developer Mode on:

   ```powershell
   Add-AppxPackage -Register "build\packaging\msix\AppxManifest.xml"
   Get-AppxPackage chengmarc.167357377D6E6 | Remove-AppxPackage   # afterwards
   ```

6. Tag the version, and publish `dist/MC CityGen-setup.exe` as the GitHub release.
7. Upload `dist/MC CityGen.msix` to Partner Center, which signs it, and fill the submission in from
   [promo/listing/microsoft.md](../promo/listing/microsoft.md): a script fills in every language's listing at once.
8. Update the forum posts: [promo/social/posting.md](../promo/social/posting.md#on-a-new-version).

### What the build needs

- Windows with Edge, and `python -m pip install .[build]`.
- [Inno Setup 6](https://jrsoftware.org/isinfo.php), for the installer.
- `makeappx.exe`, for the MSIX: from the Windows SDK, or, much smaller, the
  [Microsoft.Windows.SDK.BuildTools](https://www.nuget.org/packages/Microsoft.Windows.SDK.BuildTools) package, unzipped to
  `%LOCALAPPDATA%\MC CityGen Build\sdk-buildtools\`.

A file the app loads at runtime ships only if it's in `src/citygen/data/`, `src/citygen/gui/static/` or `src/shared/`.

## Update the promo images

```bash
python promo/generator/render.py          # everything, about 3 minutes, with the app closed
python promo/generator/render.py forums   # only one place's: store, github, portfolio or forums
```

They go to `promo/out/`, which git doesn't keep, and are uploaded by hand: `store/` to Partner Center,
`social-preview.png` in the GitHub repo's settings. The forums' pictures go straight to the website, which shows them, in
`src/site/embedded/`. The English screenshots also go there, to `readme/`, for the README and the site.

- **Words:** `promo/generator/store/captions.js`. The listing in `promo/listing/localization/` makes the same claims.
- **Cities:** `promo/generator/shared/scenes.json`. To change one, build it in the app, then run
  `python promo/generator/shared/record_scene.py <name>`.
- **After a change to how cities are made or drawn:** run `python promo/generator/shared/replay_scenes.py` first:
  `render.py` only builds the cities that are missing. Then copy `build/scenes/promo/city-render.png` over
  `promo/generator/shared/modern-city.png`.

## Update the landing page

[citygen.chengmarc.com](https://citygen.chengmarc.com/) is `src/site/` and `src/shared/`. To see it before pushing:

```bash
python packaging/build_site.py
python -m http.server -d dist/site
```

- **Words:** English is in `index.html` and `tutorial.html`; the other languages are in
  `scripts/home-page-words.json` and `scripts/tutorial-words.json`. The build stops if one is missing.
- **City planner:** `scripts/city-planner.js` is the app's planner again, in JavaScript. Change both together;
  `tests/test_site_planner.py` compares them, and needs Node.js.
- **Buildings and blocks:** `assets/city-planner/` and `assets/blocks/` are made from the app's. After changing the sample world, the block
  colours or the renderer, run `python packaging/site_buildings.py` with the app closed. If the
  sample world changed, a test says which numbers to update in `index.html` and `promo/generator/forums/post.html`.
- **The numbers section** (`big.*`): counted in 1,080 × 1,080 cities of the sample world's buildings. 8 million blocks and 226
  high are modern, 1,000+ buildings medieval. No test checks them: after changing the sample world, build a city of each at the
  largest size and count again, in every language.
- **Folders:** the pages are at the top, and their scripts, styles and words in `scripts/`. `assets/` has what only
  the website shows, in folders named for where it's seen, and can change freely. `embedded/` has what
  other sites show: an edit changes it there too. Nothing in it is deleted, and if something moves, its old address goes in
  `src/site/_redirects`: make the file, there's none now.
- **Pictures:** `assets/home-page/` and `assets/tutorial/` are put in by hand. Move one that's been public, and its old address goes in `_redirects`.

A file's place in `src/site/` is its address: `src/site/embedded/posts/top-en.jpg` is at
`https://citygen.chengmarc.com/embedded/posts/top-en.jpg`. Posts elsewhere show only what's in `embedded/`.
