"""The region map's picture: the source world drawn from above, cached on disk once per world.

It's drawn while the user is still choosing the areas to extract, so it isn't part of any tab's run.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import struct
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from citygen.tools.surface import draw_surface
from citygen.tools.world_reader import chunk_nbt, read_region, resolve_region_dir, World

# Where there's no world (no chunk, or nothing but air), the map is transparent: it shows whatever it's drawn on.
EMPTY = (0, 0, 0, 0)
MAX_PREVIEW_SIZE = 2048
PARTIAL_EVERY_SECONDS = 0.4
PROGRESS_EVERY_SECONDS = 0.05
MAX_THREADS = 6   # more draw it no faster, and would take the page's share of the processor
REGION_FILE_PATTERN = re.compile(r"^r\.(-?\d+)\.(-?\d+)\.mca$")


def _region_coords(region_dir):
    """The regions with a chunk in them, or all of them if none has. The game leaves empty region files behind, some a
    long way out, which would shrink the world to a speck on its own map."""
    regions, empty = [], []
    for path in Path(region_dir).glob("r.*.*.mca"):
        match = REGION_FILE_PATTERN.match(path.name)
        if match is not None:
            with open(path, "rb") as f:
                has_chunks = any(f.read(4096))   # where each chunk is in the file: 0 for none
            (regions if has_chunks else empty).append((int(match.group(1)), int(match.group(2))))
    return regions or empty


def region_world_bounds(region_dir):
    coords = _region_coords(region_dir)
    if not coords:
        raise FileNotFoundError(f"No MC region files were found in {region_dir}")
    min_rx = min(rx for rx, _rz in coords)
    max_rx = max(rx for rx, _rz in coords)
    min_rz = min(rz for _rx, rz in coords)
    max_rz = max(rz for _rx, rz in coords)
    return (
        min_rx * 512,
        (max_rx + 1) * 512 - 1,
        min_rz * 512,
        (max_rz + 1) * 512 - 1,
    )


def _sampled(chunk, origin, step):
    """The columns of a chunk the map shows along one axis, when it shows every ``step``-th from ``origin``: the first
    one's pixel, and where it is in the chunk (16 or more when the map steps over the chunk)."""
    start = (chunk << 4) - origin
    pixel = -(-start // step)
    return pixel, pixel * step - start


def render_topdown_preview(save_path, *, on_progress=None, on_partial=None):
    """The world from above as ``(image, meta)``; ``meta`` maps its pixels to blocks (x0..x1, z0..z1, ``step`` blocks
    a pixel).

    It's drawn a row of chunks at a time, from the top, each region's part of a row on whichever thread is free:
    ``on_progress(done, total)`` as rows are finished, at most every ``PROGRESS_EVERY_SECONDS`` but always after the
    last, and ``on_partial(image, meta)`` with the finished rows, at most every ``PARTIAL_EVERY_SECONDS``, for showing
    it as it's drawn.
    """
    from PIL import Image

    region_dir = World(save_path).region_dir
    x0, x1, z0, z1 = region_world_bounds(region_dir)
    span_x = x1 - x0 + 1
    span_z = z1 - z0 + 1
    step = max(1, math.ceil(max(span_x, span_z) / MAX_PREVIEW_SIZE))

    width = math.ceil(span_x / step)
    height = math.ceil(span_z / step)
    image = np.zeros((height, width, 4), dtype=np.uint8)   # all EMPTY until drawn
    meta = {"x0": x0, "x1": x1, "z0": z0, "z1": z1, "step": step}

    # Every row of the map, with or without regions in it: the progress is also how far down the map it is.
    region_rows = {rz: [] for rz in range(z0 >> 9, (z1 >> 9) + 1)}
    for rx, rz in _region_coords(region_dir):
        region_rows[rz].append(rx)
    region_rows = list(region_rows.items())
    total = len(region_rows) * 32
    done = 0
    last_progress = last_partial = time.monotonic()

    drawn, unreadable = [], []   # appended to from every thread

    def draw(region, rx, cz):
        top, first_z = _sampled(cz, z0, step)
        if first_z >= 16:
            return
        for cx in range(rx * 32, rx * 32 + 32):
            left, first_x = _sampled(cx, x0, step)
            if first_x >= 16:
                continue
            try:
                nbt = chunk_nbt(region, cx, cz, region_dir)
                if nbt is not None:
                    draw_surface(nbt, image, top, left, first_x, first_z, step)
                    drawn.append((cx, cz))
            except (ValueError, OSError, EOFError, struct.error, zlib.error) as exc:
                unreadable.append(exc)   # a damaged chunk, or a kind that can't be read: a gap in the map

    def row_done(cz):
        nonlocal done, last_progress, last_partial
        done += 1
        now = time.monotonic()
        if on_progress is not None and (done == total or now - last_progress >= PROGRESS_EVERY_SECONDS):
            last_progress = now
            on_progress(done, total)
        if on_partial is not None and done < total and now - last_partial >= PARTIAL_EVERY_SECONDS:
            last_partial = now
            so_far = image.copy()
            so_far[_sampled(cz + 1, z0, step)[0]:] = EMPTY   # rows still being drawn
            on_partial(Image.fromarray(so_far, "RGBA"), meta)

    pool = ThreadPoolExecutor(min(MAX_THREADS, os.cpu_count() or 1), thread_name_prefix="map")
    try:
        def start(index):
            """Read a row of regions, and queue its rows of chunks."""
            if index == len(region_rows):
                return []
            rz, rxs = region_rows[index]
            regions = [(rx, pool.submit(read_region, region_dir, rx, rz)) for rx in rxs]
            return [
                (cz, [pool.submit(lambda f=file, rx=rx, cz=cz: draw(f.result() or b"", rx, cz)) for rx, file in regions])
                for cz in range(rz * 32, rz * 32 + 32)
            ]

        # One row of regions ahead, so the threads never wait, and no more, so a big world is never all in memory.
        drawing = start(0)
        for index in range(len(region_rows)):
            ahead = start(index + 1)
            while drawing:
                cz, parts = drawing.pop(0)
                for part in parts:
                    part.result()
                row_done(cz)
            drawing = ahead
    finally:
        pool.shutdown(cancel_futures=True)   # after an error, what's queued is dropped

    if unreadable and not drawn:
        raise unreadable[0]
    return Image.fromarray(image, "RGBA"), meta


# --- The cache

# Raise when the same world is drawn differently: the maps cached before are then drawn again.
DRAWING = 3


def _preview_cache_paths(save_path, cache_dir):
    key = hashlib.md5(str(save_path).encode()).hexdigest()[:16]
    cache_dir = Path(cache_dir)
    return cache_dir / f"{key}.png", cache_dir / f"{key}.json"


def _preview_region_mtime(save_path):
    try:
        region_dir = resolve_region_dir(save_path)
        mtimes = [p.stat().st_mtime for p in Path(region_dir).glob("*.mca")]
        return max(mtimes) if mtimes else 0.0
    except Exception:
        return 0.0


def cached_topdown_preview(save_path, cache_dir, on_progress=None, on_partial=None):
    """The world's top-down preview as ``(png_path, meta)``, rendered only when the cache is stale.

    The cache in ``cache_dir`` is keyed on save_path and invalidated when
    any .mca file changes, so reopening the region map is instant. ``on_progress``
    and ``on_partial(png_path, meta)`` are only called on a cache miss (an actual
    render): each picture so far is saved beside the cache as its own
    ``<key>.partial-<n>.png``, so a page still fetching one gets that picture and not
    a later one. A render clears the last render's; every launch clears them all.
    """
    png_path, json_path = _preview_cache_paths(save_path, cache_dir)
    mtime = _preview_region_mtime(save_path)

    if png_path.exists() and json_path.exists():
        try:
            with open(json_path) as f:
                cached_meta = json.load(f)
            if cached_meta.get("mtime") == mtime and cached_meta.get("drawing") == DRAWING:
                return png_path, {k: v for k, v in cached_meta.items() if k not in ("mtime", "drawing")}
        except Exception:
            pass  # fall through to re-render on any cache read failure

    png_path.parent.mkdir(parents=True, exist_ok=True)
    for old in png_path.parent.glob(f"{png_path.stem}.partial-*.png"):
        old.unlink(missing_ok=True)
    partials = 0

    def save_partial(image, meta):
        nonlocal partials
        partials += 1
        path = png_path.with_name(f"{png_path.stem}.partial-{partials}.png")
        image.save(path)
        on_partial(path, meta)

    image, meta = render_topdown_preview(
        save_path, on_progress=on_progress, on_partial=save_partial if on_partial is not None else None,
    )
    image.save(png_path)
    with open(json_path, "w") as f:
        json.dump({**meta, "mtime": mtime, "drawing": DRAWING}, f)
    return png_path, meta
