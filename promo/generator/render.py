"""Render every designed image of the app, by where it goes:

    promo/out/store/<code>/              uploaded to Partner Center, one folder per language: the logos and the
                                         screenshots (../listing/microsoft.md says where each goes)
    promo/out/social-preview.png         GitHub's social preview, uploaded in the repo's Settings -> Social preview
    promo/out/portfolio.png              a square tile for the portfolio section of a job profile
    src/site/app-icon.png, screenshots/  the icon and the English screenshots, smaller, for the README and the site,
                                         whose address any post can show them from
    promo/out/signatures/                the forum signatures (../social/how-to-post.md), one per language, copied to
    src/site/signatures/                 whose address every forum shows them from: never rename one
    promo/out/posts/                     the forum posts' pictures (../social/sites/), 900 wide, copied to
    src/site/posts/                      whose address the posts show them from: never rename one

They are drawn by the pages beside this script (logo.html, shots.html, social.html, portfolio.html, signature.html,
post.html) from the app's
own files: its icon, its cities, and its window in each language, which capture_windows.py shoots
first from the cities replay_scenes.py builds. Uses Microsoft Edge, which comes with Windows, in headless mode.

Git keeps only the site's images. Everything in promo/out/ is uploaded by hand, so it's made again whenever
it's needed, and never kept.

Run from the repo root: python promo/generator/render.py
With --no-store, only what doesn't need the app's window: the social preview, the portfolio tile, the
signatures, the posts' pictures and the site's icon, in a few seconds.
"""

from __future__ import annotations

import argparse
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

GENERATOR = Path(__file__).resolve().parent
ROOT = GENERATOR.parents[1]
STORE = "promo/out/store"
SIGNATURES = "promo/out/signatures"
POSTS = "promo/out/posts"
EDGE_PROFILE = ROOT / "build" / "edge-render"  # a profile of its own, so a running Edge isn't involved

# Every image is in every language, with captions.js's words, each in its own folder, and with the language in its name.
LANGUAGES = ("en", "de", "es", "fr", "ja", "pt", "ru", "zh")
SHOTS = ("promo", "styles", "houses", "landmarks")

SITE = ROOT / "src" / "site"
SITE_SCREENSHOT = (1600, 900)

# The forum posts' pictures. Those with words are drawn per language, by post.html, and named with it, for the languages
# that have the new post so far. The rest are crops of the site's own: the file, what's kept of it, and its width in the
# post. The app's window is cropped out of each language's first Store screenshot.
POST_LANGUAGES = ("en", "fr", "zh")
POST_DRAWN = {"top": 420, "how": 400}   # each one's height
POST_CROPS = {
    "castle": ("photos/castle.webp", (480, 60, 1480, 824), 445),
    "village": ("photos/village.webp", (560, 256, 1560, 1020), 445),
    "street": ("photos/street.webp", (0, 130, 1920, 1080), 900),
}
POST_WINDOW = (498, 88, 1544, 812), 760   # in a screenshot of SITE_SCREENSHOT's size

# Each image: file (from the repo root), page (with its hash), its size in CSS pixels, and its scale.
# Partner Center's sizes: screenshots 1366 x 768 or larger, box art 2160 x 2160, poster art 1440 x 2160, tile 300 x 300.
STORE_IMAGES = [
    *(
        (f"{STORE}/{code}/screenshot-{number}-{code}.png", f"shots.html#{code}.{shot}", 1366, 768, 2)
        for code in LANGUAGES
        for number, shot in enumerate(SHOTS, 1)
    ),
    *((f"{STORE}/{code}/box-art-2160-{code}.png", f"logo.html#{code}", 1080, 1080, 2) for code in LANGUAGES),
    *((f"{STORE}/{code}/poster-art-1440x2160-{code}.png", f"logo.html#{code}", 720, 1080, 2) for code in LANGUAGES),
    *((f"{STORE}/{code}/store-logo-300-{code}.png", f"logo.html#{code}.tile.300", 300, 300, 1) for code in LANGUAGES),
]
# GitHub's social preview: 1280 x 640, under 1 MB (MAX_BYTES). The portfolio tile: square, mostly seen as a small thumbnail.
OTHER_IMAGES = [
    ("promo/out/social-preview.png", "social.html", 1280, 640, 1),
    ("promo/out/portfolio.png", "portfolio.html", 1080, 1080, 1),
    ("src/site/app-icon.png", "logo.html#en.tile.180", 180, 180, 1),
    *((f"{SIGNATURES}/signature-{code}.png", f"signature.html#{code}", 700, 160, 1) for code in LANGUAGES),
]
IMAGES = STORE_IMAGES + OTHER_IMAGES
# Most bytes a file may have, where a site limits it.
MAX_BYTES = {"promo/out/social-preview.png": 1_000_000}


def find_edge() -> str:
    for root in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if root:
            path = Path(root) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if path.is_file():
                return str(path)
    raise SystemExit("Microsoft Edge wasn't found.")


def png_size(path: Path) -> tuple[int, int]:
    with path.open("rb") as f:
        header = f.read(24)
    return struct.unpack(">II", header[16:24])


def render(edge: str, name: str, page: str, width: int, height: int, scale: int) -> None:
    file = ROOT / name
    file.parent.mkdir(parents=True, exist_ok=True)
    page_file, _, page_hash = page.partition("#")
    url = (GENERATOR / page_file).as_uri() + (f"#{page_hash}" if page_hash else "")
    # --virtual-time-budget lets the page load what it fetches before the shot is taken, without waiting in real time.
    args = [
        edge, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
        f"--user-data-dir={EDGE_PROFILE}", f"--force-device-scale-factor={scale}",
        f"--window-size={width},{height}", "--virtual-time-budget=5000", f"--screenshot={file}",
    ]
    if ".tile." in page:   # transparent around the icon
        args.append("--default-background-color=00000000")
    file.unlink(missing_ok=True)
    subprocess.run([*args, url], check=False, capture_output=True)

    if not file.is_file():
        raise SystemExit(f"Edge didn't write {name}.")
    size = png_size(file)
    expected = (width * scale, height * scale)
    if size != expected:
        raise SystemExit(f"{name} is {size[0]} x {size[1]}, expected {expected[0]} x {expected[1]}.")
    limit = MAX_BYTES.get(name)
    if limit:
        # Edge's PNG isn't compressed as far as it goes: the same pixels, saved again at PNG's best, are smaller.
        from PIL import Image

        with Image.open(file) as image:
            image.load()
        image.save(file, optimize=True)
        if file.stat().st_size > limit:
            raise SystemExit(f"{name} is {file.stat().st_size:,} bytes, over {limit:,}: make the page simpler, "
                             "such as its backdrop more blurred.")
    print(f"{name}  {size[0]} x {size[1]}" + (f"  {file.stat().st_size:,} bytes" if limit else ""))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-store", action="store_true",
                        help="only the social preview, the portfolio tile, the signatures, the posts' pictures and the site's icon")
    no_store = parser.parse_args().no_store

    edge = find_edge()
    if not no_store:
        from capture_windows import capture   # it needs the citygen package, which nothing else here does

        capture(edge, LANGUAGES)
        for folder in (ROOT / STORE / code for code in LANGUAGES):
            folder.mkdir(parents=True, exist_ok=True)
            for old in folder.glob("*.png"):
                old.unlink()

    for image in OTHER_IMAGES if no_store else IMAGES:
        render(edge, *image)
    for code in LANGUAGES:
        name = f"signature-{code}.png"
        (SITE / "signatures").mkdir(exist_ok=True)
        shutil.copyfile(ROOT / SIGNATURES / name, SITE / "signatures" / name)

    if not no_store:
        save_site_screenshots(ROOT / STORE / "en", SITE / "screenshots")
    save_post_pictures(edge, ROOT / POSTS, SITE / "posts")


def save_post_pictures(edge: str, out: Path, folder: Path) -> None:
    """Draw and crop the posts' pictures into ``out``, as JPEG, and copy them to ``folder``."""
    from PIL import Image

    def save(image: Image.Image, name: str) -> None:
        image.convert("RGB").save(out / f"{name}.jpg", quality=90, optimize=True, progressive=True)
        shutil.copyfile(out / f"{name}.jpg", folder / f"{name}.jpg")

    out.mkdir(parents=True, exist_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    for code in POST_LANGUAGES:
        for name, height in POST_DRAWN.items():
            drawn = f"{POSTS}/{name}-{code}.png"
            render(edge, drawn, f"post.html#{code}.{name}", 900, height, 1)
            with Image.open(ROOT / drawn) as image:
                save(image, f"{name}-{code}")
            (ROOT / drawn).unlink()
    crops = [(name, SITE / file, box, width, 1) for name, (file, box, width) in POST_CROPS.items()]
    for code in POST_LANGUAGES:
        # English's is kept in the site. Another's is only there once the Store's images have been made.
        file = SITE / "screenshots" / "1-promo.jpg" if code == "en" else ROOT / STORE / code / f"screenshot-1-{code}.png"
        if file.is_file():
            with Image.open(file) as image:
                crops.append((f"app-{code}", file, *POST_WINDOW, image.width / SITE_SCREENSHOT[0]))
    for name, file, box, width, scale in crops:
        with Image.open(file) as image:
            part = image.crop(tuple(round(edge * scale) for edge in box))
        save(part.resize((width, round(part.height * width / part.width)), Image.Resampling.LANCZOS), name)


def save_site_screenshots(english: Path, folder: Path) -> None:
    """Save the screenshots in ``english`` into ``folder``, smaller and as JPEG."""
    from PIL import Image

    folder.mkdir(parents=True, exist_ok=True)
    for number, shot in enumerate(SHOTS, 1):
        file = folder / f"{number}-{shot}.jpg"
        with Image.open(english / f"screenshot-{number}-en.png") as image:
            image.convert("RGB").resize(SITE_SCREENSHOT, Image.Resampling.LANCZOS).save(
                file, quality=88, optimize=True, progressive=True)
        print(f"site/screenshots/{file.name}  {file.stat().st_size:,} bytes")


if __name__ == "__main__":
    if sys.platform != "win32":
        raise SystemExit("render.py runs on Windows, with Microsoft Edge.")
    main()
