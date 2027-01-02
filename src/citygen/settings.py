"""What a run is set up with: the algorithm's knobs, and the bundled world's sample areas.

:class:`Algo` holds the per-run knobs; the generator takes one as an argument and never reads :data:`ALGO`, which is
only the defaults the form starts from.
"""

from __future__ import annotations

from dataclasses import dataclass

CELL = 9  # simulation pixels and production blocks per fine cell; fixed by the asset geometry
CHUNK_SIZE = 16  # MC's chunk edge, in blocks; gui/static/region/region.js snaps to the same chunks
DEFAULT_SEED = 5


@dataclass(frozen=True)
class Algo:
    fine: int = 80  # fine grid edge (fine x fine cells); rounded down to even, since coarse = fine // 2

    # forced gap between parallel lines
    gap_mixed: int = 5  # fine-cell clearance between a small street and a big corridor band
    gap_big: int = 5  # coarse-cell spacing step between big avenues (higher = fewer big roads)
    gap_small: int = 5  # min fine-cell spacing between small streets (lower = more small roads)

    # forced padding from canvas edge
    pad_big: int = 5  # coarse-cell padding for big road positions from the grid edge
    pad_small: int = 5  # fine-cell padding for small road positions from the grid edge

    # forced L-corners and T-intersections
    n_big_corners: int = 5
    n_small_corners: int = 5
    n_big_tees: int = 5
    n_small_tees: int = 5

    banned_buildings: frozenset[str] = frozenset()  # building IDs to skip during placement
    landmark_spacing: int = 5  # min fine-cell distance between landmark footprints
    type1_top_fit_choices: int = 5  # each type-1 frontage point picks randomly among this many best fits


ALGO = Algo()


# --- The areas


@dataclass(frozen=True, slots=True)
class Area:
    """A part of the source world, by its first and last blocks along x and z."""
    x0: int
    x1: int
    z0: int
    z1: int

    @classmethod
    def between(cls, start, end):
        """The area between two ``(x, y, z)`` block corners, in either order."""
        (x0, x1), (z0, z1) = sorted((start[0], end[0])), sorted((start[2], end[2]))
        return cls(x0, x1, z0, z1)

    def touches(self, other):
        """Whether the two overlap or are side by side."""
        return (self.x0 <= other.x1 + 1 and other.x0 <= self.x1 + 1
                and self.z0 <= other.z1 + 1 and other.z0 <= self.z1 + 1)

    def chunks(self):
        """Every chunk the area touches, partial ones included."""
        return [(cx, cz) for cx in range(self.x0 // CHUNK_SIZE, self.x1 // CHUNK_SIZE + 1)
                for cz in range(self.z0 // CHUNK_SIZE, self.z1 // CHUNK_SIZE + 1)]


# Areas of the bundled world, as the (start, end) block corners the Extract tab saves. Only x and z select: markers are
# found anywhere in BUILD_MARKER_Y_RANGE.

# The road sets that come with the app, for a city from any world. The first is the default.
ROAD_SETS = {
    "modern": ((-80, 65, 16), (-17, 75, 127)),
    "medieval": ((-144, 65, 16), (-81, 75, 127)),
}

# The bundled world's buildings are in four styles, each a band of it, the houses west of x 0 and the landmarks east, and
# each kind has a list of areas. The app doesn't offer them: the recorded cities (content/cities/scenes.json) name them.
SAMPLE_STYLES = {
    "thatched_village": {"house": [((-128, 64, -80), (-17, 65, -17))], "landmark": [((16, 64, -80), (207, 65, -17))]},
    "red_roof_town": {"house": [((-96, 64, -160), (-17, 65, -97))], "landmark": [((16, 64, -160), (127, 65, -97))]},
    "brick_old_town": {"house": [((-272, 64, -304), (-17, 65, -177))], "landmark": [((16, 64, -304), (303, 65, -177))]},
    "new_city": {"house": [((-208, 64, -448), (-17, 65, -321))], "landmark": [((16, 64, -448), (335, 65, -321))]},
}
_STADIUM_AND_CRANES = ((16, 64, 16), (207, 65, 127))   # beside the roads, away from every style


def _together(first, second):
    return {kind: [*SAMPLE_STYLES[first][kind], *SAMPLE_STYLES[second][kind]] for kind in ("house", "landmark")}


# The two looks a city has, as its roads do: each is two of the styles.
SAMPLE_STYLES |= {"medieval": _together("thatched_village", "red_roof_town"), "modern": _together("new_city", "brick_old_town")}
SAMPLE_STYLES["modern"]["landmark"].append(_STADIUM_AND_CRANES)

# What a fresh install extracts.
SAMPLE_AREAS = SAMPLE_STYLES["modern"]

BUILD_MARKER_Y_RANGE = (60, 230)
