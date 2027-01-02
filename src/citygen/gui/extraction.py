"""The record of the pieces in ``appdata/``: what they were made from, written once an extraction has made them all.

Without it there's nothing to build from, and while it still matches, extracting again would make the same pieces.
"""

from __future__ import annotations

import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path

from citygen import step1_extract
from citygen.paths import EXTRACTION_STAMP
from citygen.tools.world_reader import resolve_region_dir


def _made_from(world, areas, roads):
    """Everything the pieces depend on: the world and its region files as they are, the areas, the roads, and the app
    that extracts them (another build of it may do it differently, or come with other roads)."""
    def as_it_is(path):
        stat = os.stat(path)
        return [os.path.basename(path), stat.st_size, stat.st_mtime_ns]

    return {
        "app": as_it_is(sys.executable if getattr(sys, "frozen", False) else step1_extract.__file__),
        "world": world,
        "regions": [as_it_is(path) for path in sorted(Path(resolve_region_dir(world)).glob("*.mca"))],
        "areas": areas,
        "roads": roads,
    }


def ready():
    """Whether there are pieces to build from."""
    return os.path.exists(EXTRACTION_STAMP)


def made_at():
    """When the pieces were made, which tells one extraction's from another's."""
    return os.stat(EXTRACTION_STAMP).st_mtime_ns


def is_current(world, areas, roads):
    """Whether the pieces are what extracting this again would make."""
    try:
        with open(EXTRACTION_STAMP, encoding="utf-8") as fh:
            return json.load(fh) == _made_from(world, areas, roads)
    except (OSError, ValueError):
        return False


@contextmanager
def recorded(world, areas, roads):
    """Record the extraction run inside it, if it succeeds: until then, there's nothing to build from."""
    made_from = _made_from(world, areas, roads)
    Path(EXTRACTION_STAMP).unlink(missing_ok=True)
    yield
    os.makedirs(os.path.dirname(EXTRACTION_STAMP), exist_ok=True)
    with open(EXTRACTION_STAMP, "w", encoding="utf-8") as fh:
        json.dump(made_from, fh)
