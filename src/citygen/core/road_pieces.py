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

from citygen.core.road_network import iter_tile_catalogue, rot_ports
from citygen.errors import RunFailure
from citygen.tools.schem import read_tile, rot_tile, Tile

_FILL_TOKEN = "fill"
_GROUND_FILL_PREFIX = "18"
_BASE_PORTS = {name[:2]: base for _layer, base, name in iter_tile_catalogue()}
_REQUIRED_PREFIXES = {*_BASE_PORTS, _GROUND_FILL_PREFIX}


def missing_pieces(names):
    """The prefixes, in order, of the pieces a city needs that aren't among ``names``. The fill props are optional."""
    return sorted(_REQUIRED_PREFIXES - {name[:2] for name in names})


class RoadPieces(NamedTuple):
    tiles: dict[str, Tile]  # network tiles by prefix ("02"), turned as the catalogue has them
    fill_props: list[Tile]
    ground_fill: Tile


def _tile_port_dirs(tile):
    """Directions (N=z0, S=zmax, W=x0, E=xmax) where road surface reaches the edge."""
    width, length = tile.width, tile.length

    def road(x, z):
        return any("gray_concrete" in layer[z][x] for layer in tile.cells)

    xs = range(int(width * 0.25), int(width * 0.75) + 1)
    zs = range(int(length * 0.25), int(length * 0.75) + 1)
    edges = {
        "N": [(x, 0) for x in xs], "S": [(x, length - 1) for x in xs],
        "W": [(0, z) for z in zs], "E": [(width - 1, z) for z in zs],
    }
    return {direction for direction, edge in edges.items() if any(road(x, z) for x, z in edge)}


def _as_in_catalogue(prefix, tile):
    """A network tile turned from however it was built in the world to its orientation in the road catalogue."""
    detected = _tile_port_dirs(tile)
    turns = next((k for k in range(4) if {side for side, _size in rot_ports(_BASE_PORTS[prefix], k)} == detected), 0)
    return rot_tile(tile, -turns)


def load_road_pieces(roads_dir):
    """Every road piece extracted into ``roads_dir``, as Tiles; raises if the ground fill is missing."""
    pieces = {Path(path).stem: read_tile(path) for path in sorted(glob.glob(os.path.join(roads_dir, "*.schem")))}
    ground_fill = next((tile for name, tile in pieces.items() if name[:2] == _GROUND_FILL_PREFIX), None)
    if ground_fill is None:
        raise RunFailure("no_ground_fill", "missing road ground-fill asset 18 among the extracted road pieces; extract again")
    return RoadPieces(
        {name[:2]: _as_in_catalogue(name[:2], tile) for name, tile in pieces.items() if name[:2] in _BASE_PORTS},
        [tile for name, tile in pieces.items() if _FILL_TOKEN in name and name[:2] != _GROUND_FILL_PREFIX],
        ground_fill,
    )
