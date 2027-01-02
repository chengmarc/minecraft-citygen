"""The extracted road pieces by kind: the road network's tiles, the fill props, and the ground fill.

Everything extracted from the road area lands in one folder, told apart by name: a piece whose two-character prefix is
a tile's in the road catalogue is a network tile; any other named with ``fill`` is a fill prop, dropped into empty lot
cells; asset 18 is the ground fill, laid under every empty lot cell.
"""

from __future__ import annotations

import glob
import os
from pathlib import Path
from typing import NamedTuple

from citygen.core.road_network import iter_tile_catalogue
from citygen.errors import RunFailure
from citygen.tools.schem import read_tile, Tile

_FILL_TOKEN = "fill"
_GROUND_FILL_PREFIX = "18"
_ROAD_TILE_PREFIXES = frozenset(name[:2] for _layer, _base, name in iter_tile_catalogue())
_REQUIRED_PREFIXES = _ROAD_TILE_PREFIXES | {_GROUND_FILL_PREFIX}


def missing_pieces(names):
    """The prefixes, in order, of the pieces a city needs that aren't among ``names``. The fill props are optional."""
    return sorted(_REQUIRED_PREFIXES - {name[:2] for name in names})


class RoadPieces(NamedTuple):
    tiles: dict[str, Tile]  # network tiles by prefix ("02")
    fill_props: list[Tile]
    ground_fill: Tile


def load_road_pieces(roads_dir):
    """Every road piece extracted into ``roads_dir``, as Tiles; raises if the ground fill is missing."""
    pieces = {Path(path).stem: read_tile(path) for path in sorted(glob.glob(os.path.join(roads_dir, "*.schem")))}
    ground_fill = next((tile for name, tile in pieces.items() if name[:2] == _GROUND_FILL_PREFIX), None)
    if ground_fill is None:
        raise RunFailure("no_ground_fill", "missing road ground-fill asset 18 among the extracted road pieces; extract again")
    return RoadPieces(
        {name[:2]: tile for name, tile in pieces.items() if name[:2] in _ROAD_TILE_PREFIXES},
        [tile for name, tile in pieces.items() if _FILL_TOKEN in name and name[:2] != _GROUND_FILL_PREFIX],
        ground_fill,
    )
