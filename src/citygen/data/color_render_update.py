#!/usr/bin/env python
"""Regenerate the renderer block-color lookup CSV from a downloaded MC client JAR.

A maintenance script, run from a checkout; it sits beside the CSV it writes and ships with it, but the app never
runs it.
"""

from __future__ import annotations

import argparse
import colorsys
import csv
import hashlib
import json
import math
import shutil
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[3]  # the repo: data/ -> citygen/ -> src/ -> root
JAR_DIR = ROOT / "build"  # the downloaded client JAR, kept so a re-run skips the download
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "color_render.csv"
VERSION_MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
HTTP_TIMEOUT_SECONDS = 120

# Historical block ids that were renamed in later versions. The generator scans a
# single (modern) client JAR, which no longer carries the old ids -- but MC CityGen
# copies block strings verbatim from the *source* world, so an export from an
# older world still contains e.g. `minecraft:grass` (now `short_grass`). We emit
# an alias row for each, reusing the current block's colour, so the renderer
# colours them instead of falling back to the unknown-block magenta.
RENAMED_ALIASES = {
    "minecraft:sign": "minecraft:oak_sign",       # renamed in 1.14
    "minecraft:wall_sign": "minecraft:oak_wall_sign",
    "minecraft:grass_path": "minecraft:dirt_path",   # renamed in 1.17
    "minecraft:grass": "minecraft:short_grass",   # renamed in 1.20.3
    "minecraft:chain": "minecraft:iron_chain",    # renamed in 1.21.9
}

# Blocks whose textures ship grayscale and are coloured at render time via a
# model `tintindex` (biome/foliage/grass/water colour). We bake a representative
# tint so the palette isn't gray. Tinting is multiplicative: out = tex * tint/255.
FOLIAGE_TINT = (119, 171, 47)   # #77AB2F, plains foliage
GRASS_TINT = (145, 189, 89)     # #91BD59, plains grass
WATER_TINT = (63, 118, 228)     # #3F76E4, default water
EVERGREEN_TINT = (97, 153, 97)  # #619961, spruce leaves (biome-independent)
BIRCH_TINT = (128, 167, 85)     # #80A755, birch leaves (biome-independent)
LILY_PAD_TINT = (32, 128, 48)   # #208030, lily pad (biome-independent)

# Leaves the game colours with the biome foliage map. Birch and spruce use their
# own constants; cherry/azalea/pale_oak ship pre-coloured textures and are NOT
# listed here even though their models declare a `tintindex`.
_FOLIAGE_LEAVES = {
    "oak_leaves", "jungle_leaves", "acacia_leaves", "dark_oak_leaves", "mangrove_leaves",
}
_GRASS_TINTED_BLOCKS = {
    "grass_block", "grass", "short_grass", "tall_grass", "fern", "large_fern",
    "potted_fern", "sugar_cane",
}
_WATER_TINTED_BLOCKS = {"water", "water_cauldron", "bubble_column"}

# Max channel spread for a texture to count as grayscale (colormap-tintable).
_GRAYSCALE_TOLERANCE = 16


def _tint_for_block(block_name: str) -> tuple[int, int, int] | None:
    """Representative tint colour for a block, or None if it is not tinted.

    Only applied to grayscale, `tintindex`-carrying faces (see `_is_grayish`),
    so blocks that ship pre-coloured textures are never affected.
    """
    if block_name == "spruce_leaves":
        return EVERGREEN_TINT
    if block_name == "birch_leaves":
        return BIRCH_TINT
    if block_name == "lily_pad":
        return LILY_PAD_TINT
    if block_name in _FOLIAGE_LEAVES or block_name == "vine":
        return FOLIAGE_TINT
    if block_name in _GRASS_TINTED_BLOCKS:
        return GRASS_TINT
    if block_name in _WATER_TINTED_BLOCKS:
        return WATER_TINT
    return None


def _is_grayish(rgb: tuple[int, int, int]) -> bool:
    return max(rgb) - min(rgb) <= _GRAYSCALE_TOLERANCE


def _apply_tint(rgb: tuple[int, int, int], tint: tuple[int, int, int]) -> tuple[int, int, int]:
    return tuple(round(channel * shade / 255) for channel, shade in zip(rgb, tint))


def _average(pixels: list[tuple[int, int, int]]) -> tuple[int, int, int] | None:
    if not pixels:
        return None
    count = len(pixels)
    return tuple(round(sum(pixel[i] for pixel in pixels) / count) for i in range(3))


@dataclass(frozen=True)
class Face:
    texture_path: str
    x1: float
    x2: float
    z1: float
    z2: float
    y: float
    uv: tuple[float, float, float, float]
    rotation: int
    order: int
    tinted: bool


class MCTopColorExtractor:
    def __init__(self, jar_path: Path) -> None:
        self.jar_path = jar_path
        self.zf = zipfile.ZipFile(jar_path)
        self.json_cache: dict[str, dict] = {}
        self.model_cache: dict[str, dict] = {}
        self.texture_cache: dict[str, tuple[Image.Image, tuple[int, int]]] = {}

    def __enter__(self) -> "MCTopColorExtractor":
        return self

    def __exit__(self, *_exc_info) -> None:
        self.close()

    def close(self) -> None:
        self.zf.close()

    def load_json(self, path: str) -> dict:
        if path not in self.json_cache:
            self.json_cache[path] = json.loads(self.zf.read(path))
        return self.json_cache[path]

    def normalize_model_ref(self, ref: str) -> str:
        if ref.startswith("minecraft:"):
            ref = ref.split(":", 1)[1]
        if not ref.startswith(("block/", "item/")):
            ref = f"block/{ref}"
        return f"assets/minecraft/models/{ref}.json"

    def merge_model(self, model_path: str) -> dict:
        if model_path in self.model_cache:
            return self.model_cache[model_path]

        data = self.load_json(model_path)
        merged = {"textures": {}, "elements": None}

        parent = data.get("parent")
        if parent:
            parent_model = self.merge_model(self.normalize_model_ref(parent))
            merged["textures"].update(parent_model.get("textures", {}))
            if parent_model.get("elements") is not None:
                merged["elements"] = parent_model["elements"]

        merged["textures"].update(data.get("textures", {}))
        if "elements" in data:
            merged["elements"] = data["elements"]

        self.model_cache[model_path] = merged
        return merged

    def resolve_texture_ref(self, value: object, textures: dict[str, object]) -> str | None:
        seen: set[str] = set()
        while isinstance(value, str) and (value.startswith("#") or value in textures):
            key = value[1:] if value.startswith("#") else value
            if key in seen:
                return None
            seen.add(key)
            value = textures.get(key)

        if isinstance(value, dict):
            value = value.get("sprite")

        if not isinstance(value, str) or not value:
            return None
        if value.startswith("minecraft:"):
            value = value.split(":", 1)[1]
        return f"assets/minecraft/textures/{value}.png"

    def load_texture(self, texture_path: str) -> tuple[Image.Image, tuple[int, int]]:
        if texture_path in self.texture_cache:
            return self.texture_cache[texture_path]

        with self.zf.open(texture_path) as fh:
            with Image.open(fh) as image:
                img = image.convert("RGBA")
            width, height = img.size
            frame_height = width if height >= width and height % width == 0 else height
            first_frame = img.crop((0, 0, width, frame_height))

        result = (first_frame, first_frame.size)
        self.texture_cache[texture_path] = result
        return result

    def representative_models(self, blockstate_path: str) -> list[str]:
        data = self.load_json(blockstate_path)

        if "variants" in data:
            key = "" if "" in data["variants"] else next(iter(data["variants"]))
            choice = data["variants"][key]
            if isinstance(choice, list):
                choice = choice[0]
            return [choice["model"]]

        if "multipart" in data:
            models: list[str] = []
            for part in data["multipart"]:
                apply = part["apply"]
                if isinstance(apply, list):
                    apply = apply[0]
                models.append(apply["model"])
            return models

        return []

    def default_up_uv(self, element: dict) -> tuple[float, float, float, float]:
        from_x, _, from_z = element["from"]
        to_x, _, to_z = element["to"]
        return (from_x, from_z, to_x, to_z)

    def collect_faces(self, block_name: str) -> list[Face]:
        blockstate_path = f"assets/minecraft/blockstates/{block_name}.json"
        faces: list[Face] = []
        order = 0

        for model_ref in self.representative_models(blockstate_path):
            try:
                model = self.merge_model(self.normalize_model_ref(model_ref))
            except KeyError:
                continue

            textures = model.get("textures", {})
            for element in model.get("elements") or []:
                face = element.get("faces", {}).get("up")
                if not face:
                    continue

                texture_path = self.resolve_texture_ref(face.get("texture"), textures)
                if not texture_path:
                    continue

                x1, _, z1 = element["from"]
                x2, y2, z2 = element["to"]
                if x1 == x2 or z1 == z2:
                    continue

                faces.append(
                    Face(
                        texture_path=texture_path,
                        x1=min(x1, x2),
                        x2=max(x1, x2),
                        z1=min(z1, z2),
                        z2=max(z1, z2),
                        y=y2,
                        uv=tuple(face.get("uv", self.default_up_uv(element))),
                        rotation=int(face.get("rotation", 0)) % 360,
                        order=order,
                        tinted=int(face.get("tintindex", -1)) >= 0,
                    )
                )
                order += 1

        faces.sort(key=lambda item: (item.y, item.order), reverse=True)
        return faces

    def collect_texture_paths(self, block_name: str) -> list[str]:
        blockstate_path = f"assets/minecraft/blockstates/{block_name}.json"
        texture_paths: list[str] = []
        seen: set[str] = set()

        for model_ref in self.representative_models(blockstate_path):
            try:
                model = self.merge_model(self.normalize_model_ref(model_ref))
            except KeyError:
                continue

            textures = model.get("textures", {})
            for element in model.get("elements") or []:
                for face in (element.get("faces") or {}).values():
                    texture_path = self.resolve_texture_ref(face.get("texture"), textures)
                    if texture_path and texture_path not in seen:
                        seen.add(texture_path)
                        texture_paths.append(texture_path)

            for texture_ref in textures.values():
                texture_path = self.resolve_texture_ref(texture_ref, textures)
                if texture_path and texture_path not in seen:
                    seen.add(texture_path)
                    texture_paths.append(texture_path)

        return texture_paths

    def sample_face(self, face: Face, px: int, pz: int) -> tuple[int, int, int, int] | None:
        center_x = px + 0.5
        center_z = pz + 0.5
        if not (face.x1 <= center_x < face.x2 and face.z1 <= center_z < face.z2):
            return None

        width = face.x2 - face.x1
        depth = face.z2 - face.z1
        u_frac = (center_x - face.x1) / width
        v_frac = (center_z - face.z1) / depth

        if face.rotation == 90:
            u_frac, v_frac = 1.0 - v_frac, u_frac
        elif face.rotation == 180:
            u_frac, v_frac = 1.0 - u_frac, 1.0 - v_frac
        elif face.rotation == 270:
            u_frac, v_frac = v_frac, 1.0 - u_frac

        u1, v1, u2, v2 = face.uv
        u = u1 + (u2 - u1) * u_frac
        v = v1 + (v2 - v1) * v_frac

        try:
            image, (img_w, img_h) = self.load_texture(face.texture_path)
        except KeyError:
            return None
        tex_x = min(img_w - 1, max(0, math.floor(u / 16.0 * img_w)))
        tex_y = min(img_h - 1, max(0, math.floor(v / 16.0 * img_h)))
        return image.getpixel((tex_x, tex_y))

    def average_texture_color(self, texture_paths: list[str]) -> tuple[int, int, int] | None:
        totals = [0, 0, 0]
        count = 0

        for texture_path in texture_paths:
            try:
                image, (width, height) = self.load_texture(texture_path)
            except KeyError:
                continue
            pixels = image.load()
            for y in range(height):
                for x in range(width):
                    r, g, b, a = pixels[x, y]
                    if a == 0:
                        continue
                    totals[0] += r
                    totals[1] += g
                    totals[2] += b
                    count += 1

        if not count:
            return None

        return tuple(round(total / count) for total in totals)

    def average_block_color(self, block_name: str) -> tuple[int, int, int] | None:
        faces = self.collect_faces(block_name)
        tint = _tint_for_block(block_name)
        samples: list[tuple[tuple[int, int, int], bool]] = []
        if faces:
            for pz in range(16):
                for px in range(16):
                    for face in faces:
                        rgba = self.sample_face(face, px, pz)
                        if rgba is None or rgba[3] == 0:
                            continue
                        samples.append((rgba[:3], face.tinted))
                        break

        if samples:
            # Only tint if the tintindex-carrying faces are grayscale, i.e. a
            # colormap mask. Blocks with pre-coloured textures are left as-is.
            tinted_avg = _average([rgb for rgb, tinted in samples if tinted])
            apply_tint = tint is not None and tinted_avg is not None and _is_grayish(tinted_avg)
            pixels = [
                _apply_tint(rgb, tint) if (tinted and apply_tint) else rgb
                for rgb, tinted in samples
            ]
            return _average(pixels)

        fallback = self.average_texture_color(self.collect_texture_paths(block_name))
        if fallback is not None and tint is not None and _is_grayish(fallback):
            fallback = _apply_tint(fallback, tint)
        return fallback

    def extract(self) -> list[tuple[str, int, int, int]]:
        rows: list[tuple[str, int, int, int]] = []
        for name in sorted(self.zf.namelist()):
            if not name.startswith("assets/minecraft/blockstates/") or not name.endswith(".json"):
                continue
            block_name = Path(name).stem
            if not block_name:
                continue
            color = self.average_block_color(block_name)
            if color is None:
                continue
            rows.append((f"minecraft:{block_name}", *color))
        return rows


def load_json_url(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "MC CityGen render palette updater"})
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
        return json.load(response)


def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_version_metadata(version: str | None) -> tuple[str, dict]:
    manifest = load_json_url(VERSION_MANIFEST_URL)
    version_id = version or manifest["latest"]["release"]
    for item in manifest["versions"]:
        if item.get("id") == version_id:
            return version_id, item
    raise SystemExit(f"MC version not found in manifest: {version_id}")


def download_client_jar(version: str | None) -> tuple[str, Path]:
    version_id, version_metadata = resolve_version_metadata(version)
    version_manifest = load_json_url(version_metadata["url"])
    client = version_manifest.get("downloads", {}).get("client")
    if not client:
        raise SystemExit(f"MC version {version_id} does not expose a client download.")

    download_url = client["url"]
    expected_sha1 = client.get("sha1")
    jar_path = JAR_DIR / f"mc-client-{version_id}.jar"
    temp_path = jar_path.with_suffix(".jar.part")
    JAR_DIR.mkdir(parents=True, exist_ok=True)

    if jar_path.is_file() and expected_sha1 and sha1_file(jar_path) == expected_sha1:
        return version_id, jar_path

    request = urllib.request.Request(download_url, headers={"User-Agent": "MC CityGen render palette updater"})
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
        with temp_path.open("wb") as fh:
            shutil.copyfileobj(response, fh)

    if expected_sha1:
        digest = sha1_file(temp_path)
        if digest != expected_sha1:
            temp_path.unlink(missing_ok=True)
            raise SystemExit(
                f"Downloaded client JAR SHA-1 mismatch for {version_id}: expected {expected_sha1}, got {digest}"
            )

    temp_path.replace(jar_path)
    return version_id, jar_path


def apply_renamed_aliases(
    rows: list[tuple[str, int, int, int]]
) -> list[tuple[str, int, int, int]]:
    """Add colour rows for historical (renamed) block ids, reusing the current
    block's colour, and return the palette sorted by block name.

    Only adds an alias when the old id is absent and the current id is present, so
    it is a no-op on a jar old enough to still ship the original id.
    """
    by_name = {name: (r, g, b) for name, r, g, b in rows}
    for old_id, new_id in RENAMED_ALIASES.items():
        if old_id not in by_name and new_id in by_name:
            by_name[old_id] = by_name[new_id]
    return [(name, *rgb) for name, rgb in sorted(by_name.items())]


# The renders use a more vivid copy of each colour (the vivid_* columns): texture averages come out dull, and the
# renders read better with the game's colours a step brighter. Saturation follows s' = 1 - (1 - s) ** exponent, which
# lifts muted colours (dirt, wood, grass) the most, leaves fully saturated ones alone, and keeps grays gray.
VIVID_SATURATION_EXPONENT = 1.6


def vivid(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    hue, lightness, saturation = colorsys.rgb_to_hls(*(channel / 255 for channel in rgb))
    saturation = 1 - (1 - saturation) ** VIVID_SATURATION_EXPONENT
    return tuple(round(channel * 255) for channel in colorsys.hls_to_rgb(hue, lightness, saturation))


def write_csv(rows: list[tuple[str, int, int, int]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["block_name", "r", "g", "b", "vivid_r", "vivid_g", "vivid_b"])
        writer.writerows((name, r, g, b, *vivid((r, g, b))) for name, r, g, b in rows)


def read_csv(path: Path) -> list[tuple[str, int, int, int]]:
    """The sampled colours of an existing CSV, for --vivid-only."""
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return [(row["block_name"], int(row["r"]), int(row["g"]), int(row["b"])) for row in csv.DictReader(fh)]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download an MC client JAR and regenerate src/citygen/data/color_render.csv."
    )
    parser.add_argument(
        "--version",
        help="MC version id to download. Defaults to the latest release in Mojang's manifest.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output CSV path. Defaults to {DEFAULT_OUTPUT}.",
    )
    parser.add_argument(
        "--vivid-only",
        action="store_true",
        help="Only recompute the vivid_* columns of the existing CSV; nothing is downloaded.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output_path = args.output.expanduser().resolve()
    if args.vivid_only:
        rows = read_csv(output_path)
        write_csv(rows, output_path)
        print(f"recomputed the vivid colours of {len(rows)} rows in {output_path}")
        return 0
    version_id, jar_path = download_client_jar(args.version)

    with MCTopColorExtractor(jar_path) as extractor:
        rows = apply_renamed_aliases(extractor.extract())
    write_csv(rows, output_path)
    print(f"downloaded {version_id} client JAR to {jar_path}")
    print(f"wrote {len(rows)} rows to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
