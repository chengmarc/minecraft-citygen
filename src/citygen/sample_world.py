"""Where things are in the bundled world (data/default_world/): the roads that come with the app, and its buildings by style.

Areas are the ``(start, end)`` block corners the Extract tab saves. Only x and z select: markers are found at any height in
:data:`citygen.settings.BUILD_MARKER_Y_RANGE`.
"""

from __future__ import annotations

# The road sets that come with the app, for a city from any world.
ROAD_SETS = {
    "modern": ((-80, 65, 16), (-17, 75, 127)),
    "medieval": ((-144, 65, 16), (-81, 75, 127)),
}
DEFAULT_ROADS = "modern"

# The bundled world's buildings are in four styles, each a band of it, the houses west of x 0 and the landmarks east, and
# each kind has a list of areas. The app doesn't offer them: the recorded cities (promo/generator/shared/cities/scenes.json) name them.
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
DEFAULT_STYLE = "modern"
SAMPLE_AREAS = SAMPLE_STYLES[DEFAULT_STYLE]
