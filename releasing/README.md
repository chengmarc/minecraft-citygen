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
   [promo/listing/microsoft.md](../promo/listing/microsoft.md).
8. Update the forum posts: [promo/social/how-to-post.md](../promo/social/how-to-post.md#on-a-new-version).

### What the build needs

- Windows with Edge, and `python -m pip install .[build]`.
- [Inno Setup 6](https://jrsoftware.org/isinfo.php), for the installer.
- `makeappx.exe`, for the MSIX: from the Windows SDK, or, much smaller, the
  [Microsoft.Windows.SDK.BuildTools](https://www.nuget.org/packages/Microsoft.Windows.SDK.BuildTools) package, unzipped to
  `%LOCALAPPDATA%\MC CityGen Build\sdk-buildtools\`.

A file the app loads at runtime ships only if it's in `src/citygen/data/`, `src/citygen/gui/static/` or `src/shared/`.

## Update the promo images

```bash
python promo/generator/render.py              # everything, about 3 minutes, with the app closed
python promo/generator/render.py --no-store   # only the social preview, the portfolio tile and the icon
```

They go to `promo/out/`, which git doesn't keep, and are uploaded by hand: `store/` to Partner Center, `social-preview.png`
in the GitHub repo's settings. The English screenshots also go to `src/site/screenshots/`, for the README and the site.

- **Words:** `promo/generator/captions.js`. The listing in `promo/listing/localization/` makes the same claims.
- **Cities:** `promo/generator/scenes.json`. To change one, build it in the app, then run
  `python promo/generator/record_scene.py <name>`.
- **After a change to how cities are made or drawn:** run `python promo/generator/replay_scenes.py` first.

## Update the landing page

[citygen.chengmarc.com](https://citygen.chengmarc.com/) is `src/site/` and `src/shared/`. To see it before pushing:

```bash
python packaging/build_site.py
python -m http.server -d dist/site
```

- **Words:** English is in `index.html` and `tutorial.html`; the other languages are in `i18n.json` and
  `i18n-tutorial.json`. The build stops if one is missing.
- **City planner:** `planner.js` is the app's planner again, in JavaScript. Change both together;
  `tests/test_site_planner.py` compares them, and needs Node.js.
- **Buildings and blocks:** `rendered/` and `blocks/` are made from the app's. After changing the sample world, the block
  colours or the renderer, run `python promo/generator/landing_page.py` with the app closed.
- **Photos:** `photos/` is put in by hand.

Everything in `src/site/` is at `https://citygen.chengmarc.com/site/`, for posts elsewhere: `app-icon.png`,
`badges/download.png`, `screenshots/1-promo.jpg`, `photos/skyline.webp`.
