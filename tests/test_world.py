"""Source-world reading: its version, the Anvil reader, ground detection, and marker parsing.

Assets are authored on a flat terrain surface; detection recovers that surface Y
(via a column scan, not the paste-stale heightmap) so extraction follows the
ground plane wherever the source world is seated. Grown leaves (persistent=false)
decay after a paste unless a log stays in range, so a stable export rewrites them
to persistent=true.
"""
import io
import os
import shutil
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

import numpy as np
import pytest
from nbtlib import Byte, ByteArray, Compound, File, Int, List, LongArray, String

from citygen.tools import render_topdown
from citygen.tools.blocks import block_color, COLORS, is_air, UNKNOWN_BLOCK_RGBA
from citygen.tools.legacy_blocks import legacy_names
from citygen.tools.surface import draw_surface
from citygen.tools import world_reader
from citygen.tools.world_reader import World
from citygen.core import markers
from citygen.settings import Area
from citygen.core.markers import (
    extract_cuboid,
    group_marker_cuboids,
    marker_blocks_in_region,
    pair_gold_diamond_markers,
)


# --- version detection ----------------------------------------------------

class VersionTests(unittest.TestCase):
    def test_detect_world_data_version_reads_bundled_world(self):
        world = Path(__file__).resolve().parents[1] / "src" / "citygen" / "data" / "default_world"
        self.assertEqual(world_reader.detect_world_data_version(str(world)), 4786)  # bundled world is 26.1

    def test_the_bundled_world_names_no_player(self):
        from citygen.paths import DEFAULT_WORLD

        self.assertNotIn("singleplayer_uuid", File.load(Path(DEFAULT_WORLD) / "level.dat", gzipped=True)["Data"])

    def test_detect_world_data_version_is_none_without_a_readable_level_dat(self):
        with tempfile.TemporaryDirectory() as tempdir:
            self.assertIsNone(world_reader.detect_world_data_version(""))
            self.assertIsNone(world_reader.detect_world_data_version(tempdir))  # no level.dat
            (Path(tempdir) / "level.dat").write_bytes(b"not a real nbt file")
            self.assertIsNone(world_reader.detect_world_data_version(tempdir))  # corrupt
            Path(tempdir, "level.dat").write_bytes(b"")
            self.assertIsNone(world_reader.detect_world_data_version(tempdir))  # empty


# --- Anvil reader ---------------------------------------------------------

class AnvilWorldReaderTests(unittest.TestCase):
    def test_world_reports_checked_region_paths_when_region_dir_is_missing(self):
        with self.assertRaises(FileNotFoundError) as exc_info:
            World("C:/missing/world")

        message = str(exc_info.exception)
        self.assertIn("Configured save: C:/missing/world", message)
        self.assertIn(os.path.normpath("C:/missing/world/region"), message)

    def test_block_positions_in_section_returns_target_world_coordinates(self):
        palette = [
            {"Name": "minecraft:air"},
            {"Name": "minecraft:gold_block"},
            {"Name": "minecraft:emerald_block"},
        ]
        indexes = [0] * 4096
        indexes[2 * 256 + 3 * 16 + 4] = 1
        indexes[5 * 256 + 6 * 16 + 7] = 2
        world = object.__new__(World)
        world._section_palette = lambda cx, cz, sy: (palette, None)
        world._section_indexes = lambda cx, cz, sy: indexes

        self.assertEqual(
            world.block_positions_in_section(2, -1, 4, {"minecraft:gold_block", "minecraft:emerald_block"}),
            [
                (36, 66, -13, "minecraft:gold_block"),
                (39, 69, -10, "minecraft:emerald_block"),
            ],
        )


# --- a chunk's surface, from its NBT ---------------------------------------

def _pack(values, bits, *, end_to_end=False):
    """Packed into longs as the game does; ``end_to_end``, from one long into the next, as it did before 1.16."""
    if end_to_end:
        whole = sum(int(value) << (index * bits) for index, value in enumerate(values))
        longs = [whole >> at & (1 << 64) - 1 for at in range(0, len(values) * bits, 64)]
    else:
        per_long = 64 // bits
        longs = [0] * ((len(values) + per_long - 1) // per_long)
        for index, value in enumerate(values):
            longs[index // per_long] |= int(value) << (index % per_long * bits)
    return LongArray(np.array(longs, dtype=np.uint64).astype(np.int64))


FILLER = [f"minecraft:filler_{i}" for i in range(14)]   # makes an index five bits, which don't fill a long


def _indexes(blocks, names):
    """A section's palette indexes, from ``{(x, y, z): name}`` over a floor of stone at y 0."""
    indexes = [names.index("minecraft:air")] * 4096
    indexes[:256] = [names.index("minecraft:stone")] * 256
    for (x, y, z), name in blocks.items():
        indexes[y * 256 + z * 16 + x] = names.index(name)
    return indexes


NAMES = ["minecraft:air", *FILLER, "minecraft:stone", "minecraft:grass_block"]
BLOCKS = {(5, 9, 3): "minecraft:grass_block", (5, 4, 3): "minecraft:stone", (15, 15, 15): "minecraft:grass_block"}


def _palette(names):
    return List[Compound]([Compound(Name=String(name)) for name in names])


def _modern(blocks=BLOCKS, names=NAMES, *, heightmap=None):
    """A chunk of MC 1.18 on: the section at y 48, with empty ones all round it."""
    sections = [Compound(Y=Byte(y), block_states=Compound(palette=_palette(["minecraft:air"]))) for y in (-4, 4, 19)]
    sections.append(Compound(Y=Byte(3), block_states=Compound(palette=_palette(names), data=_pack(_indexes(blocks, names), 5))))
    chunk = Compound(DataVersion=Int(4790), Status=String("minecraft:full"), sections=List[Compound](sections))
    if heightmap is not None:
        chunk["Heightmaps"] = Compound(WORLD_SURFACE=_pack([heightmap] * 256, 9))
    return chunk


def _flattened(*, end_to_end):
    """A chunk of MC 1.13 to 1.17."""
    section = Compound(Y=Byte(3), Palette=_palette(NAMES), BlockStates=_pack(_indexes(BLOCKS, NAMES), 5, end_to_end=end_to_end))
    return Compound(DataVersion=Int(1631), Level=Compound(Sections=List[Compound]([Compound(Y=Byte(-1)), section])))


def _numbered():
    """A chunk of MC 1.2 to 1.12: stone is 1, grass 2."""
    numbers = {"minecraft:air": 0, "minecraft:stone": 1, "minecraft:grass_block": 2}
    blocks = np.array([numbers[NAMES[index]] for index in _indexes(BLOCKS, NAMES)], dtype=np.int8)
    section = Compound(Y=Byte(3), Blocks=ByteArray(blocks), Data=ByteArray(np.zeros(2048, dtype=np.int8)))
    return Compound(Level=Compound(Sections=List[Compound]([section])))


def _nbt(chunk):
    out = io.BytesIO()
    File(chunk).write(out)
    return out.getvalue()


def _surface(chunk, **where):
    image = np.zeros((16, 16, 4), dtype=np.uint8)
    draw_surface(_nbt(chunk), image, **where)
    return image


GRASS = (*block_color("minecraft:grass_block"), 255)
STONE = (*block_color("minecraft:stone"), 255)


@pytest.mark.parametrize("chunk", [
    _modern(), _modern(heightmap=0), _modern(heightmap=300),   # without a heightmap, and with a wrong one
    _flattened(end_to_end=False), _flattened(end_to_end=True), _numbered(),
], ids=["1.18", "heightmap-0", "heightmap-300", "1.16", "1.13", "1.12"])
def test_the_surface_is_each_columns_highest_block_in_every_chunk_format(chunk):
    expected = np.full((16, 16, 4), STONE, dtype=np.uint8)
    expected[3, 5] = expected[15, 15] = GRASS
    assert (_surface(chunk) == expected).all()


def test_what_is_left_of_a_converted_chunks_level_hides_nothing():
    chunk = _modern()
    chunk["Level"] = Compound(Structures=Compound(), Sections=List[Compound]([]))
    assert (_surface(chunk) == _surface(_modern())).all()


def test_only_every_step_th_column_is_drawn():
    image = _surface(_modern({(1, 9, 4): "minecraft:grass_block"}), top=2, left=1, first_x=1, first_z=4, step=6)

    drawn = np.argwhere(image[..., 3])
    assert drawn.min(axis=0).tolist() == [2, 1] and drawn.max(axis=0).tolist() == [3, 3]   # z 4, 10; x 1, 7, 13
    assert tuple(image[2, 1]) == GRASS and tuple(image[3, 3]) == STONE


def test_air_is_transparent_and_a_block_with_no_colour_stands_out():
    def of_one_block(name):   # no indexes
        return Compound(sections=List[Compound]([Compound(Y=Byte(0), block_states=Compound(palette=_palette([name])))]))

    assert not _surface(of_one_block("minecraft:cave_air")).any()
    assert not _surface(Compound(Level=Compound())).any()
    assert (_surface(of_one_block("minecraft:stone")) == STONE).all()
    assert (_surface(of_one_block("mod:thing")) == (*UNKNOWN_BLOCK_RGBA, 255)).all()


def test_numbered_blocks_have_todays_names_and_their_data_values_and_mods_numbers_are_read():
    names = {(number, value): name for number, value, name in legacy_names()}
    assert set(names.values()) - set(COLORS) == {"minecraft:air"}
    assert names[35, 14] == "minecraft:red_wool" and names[17, 9] == "minecraft:spruce_log"

    chunk = _numbered()
    section = chunk["Level"]["Sections"][0]
    section["Blocks"] = ByteArray(np.full(4096, 35, dtype=np.int8))
    section["Data"] = ByteArray(np.full(2048, 0x4E, dtype=np.int8))   # red (14) on even x, yellow (4) on odd
    image = _surface(chunk)
    assert tuple(image[0, 0]) == (*block_color("minecraft:red_wool"), 255)
    assert tuple(image[0, 1]) == (*block_color("minecraft:yellow_wool"), 255)

    section["Add"] = ByteArray(np.full(2048, 0x11, dtype=np.int8))
    assert (_surface(chunk) == (*UNKNOWN_BLOCK_RGBA, 255)).all()


@pytest.mark.parametrize("chunk", [_modern(), _flattened(end_to_end=True), _numbered()])
def test_a_damaged_chunk_raises_instead_of_reading_past_its_end(chunk):
    whole = _nbt(chunk)
    for end in range(0, len(whole) - 2, 7):
        with pytest.raises(ValueError):
            draw_surface(whole[:end], np.zeros((16, 16, 4), dtype=np.uint8))


def _region(chunks):
    """A region file of ``{(x, z): (compression, payload)}``."""
    header, body = bytearray(8192), b""
    for (x, z), (compression, payload) in chunks.items():
        data = struct.pack(">IB", len(payload) + 1, compression) + payload
        data += bytes(-len(data) % 4096)
        struct.pack_into(">I", header, (x + z * 32) * 4, (2 + len(body) // 4096) << 8 | len(data) // 4096)
        body += data
    return bytes(header) + body


def test_a_chunk_that_cant_be_read_is_a_gap_and_one_in_its_own_file_is_found(tmp_path):
    good = zlib.compress(_nbt(_modern()))
    (tmp_path / "region").mkdir()
    region = tmp_path / "region" / "r.0.0.mca"
    region.write_bytes(_region({(0, 0): (2, good), (1, 0): (2, good[:40]), (2, 0): (99, good), (3, 0): (0x82, b"")}))
    (tmp_path / "region" / "c.3.0.mcc").write_bytes(good)

    image, _meta = render_topdown.render_topdown_preview(tmp_path)

    assert [image.getpixel((x * 16, 0)) for x in range(5)] == [STONE, (0, 0, 0, 0), (0, 0, 0, 0), STONE, (0, 0, 0, 0)]

    region.write_bytes(_region({(0, 0): (99, good)}))        # nothing in it can be: that's said
    with pytest.raises(ValueError, match="compression"):
        render_topdown.render_topdown_preview(tmp_path)


def test_gold_markers_pair_with_closest_unused_diamonds():
    golds = [(10, 64, 10), (100, 64, 10)]
    diamonds = [(6, 70, 6), (90, 80, 2)]
    cuboids = pair_gold_diamond_markers(golds, diamonds)

    assert cuboids == [
        ((6, 10, 64, 70, 6, 10), (10, 64, 10)),
        ((90, 100, 64, 80, 2, 10), (100, 64, 10)),
    ]


def test_gold_markers_ignore_diamonds_outside_north_west_up_direction():
    cuboids = pair_gold_diamond_markers(
        golds=[(10, 64, 10)],
        diamonds=[(9, 63, 9), (11, 70, 9), (9, 70, 11)],
    )

    assert cuboids == []


def test_build_cuboids_group_by_vertical_alignment():
    cuboids = [
        ((0, 8, 80, 89, 0, 8), (8, 80, 8)),
        ((20, 28, 70, 75, 0, 8), (28, 70, 8)),
        ((0, 8, 64, 69, 0, 8), (8, 64, 8)),
        ((0, 8, 70, 79, 0, 8), (8, 70, 8)),
    ]

    components = group_marker_cuboids(cuboids, emeralds=[(9, 63, 9), (29, 70, 9)])

    assert len(components) == 2
    assert components[0].cuboids == [
        (0, 8, 64, 69, 0, 8),
        (0, 8, 70, 79, 0, 8),
        (0, 8, 80, 89, 0, 8),
    ]
    assert components[0].ground_offset == -1
    assert components[1].cuboids == [(20, 28, 70, 75, 0, 8)]


def test_build_cuboids_skip_invalid_layer_counts():
    components = group_marker_cuboids([
        ((0, 8, 64, 69, 0, 8), (8, 64, 8)),
        ((0, 8, 70, 79, 0, 8), (8, 70, 8)),
    ], emeralds=[(9, 64, 9)])

    assert components == []


def test_build_cuboids_require_emerald_adjacent_to_bottom_gold():
    components = group_marker_cuboids([
        ((0, 8, 64, 69, 0, 8), (8, 64, 8)),
    ], emeralds=[(10, 64, 10)])

    assert components == []


class _SectionMarkerWorld:
    def __init__(self, markers_by_section):
        self.markers_by_section = markers_by_section

    def block_positions_in_section(self, cx, cz, sy, block_names):
        return self.markers_by_section.get((cx, cz, sy), [])


def test_marker_blocks_in_region_clips_section_results_to_selected_bounds():
    world = _SectionMarkerWorld({
        (0, 0, 4): [
            (1, 64, 2, "minecraft:gold_block"),
            (20, 64, 2, "minecraft:diamond_block"),  # outside X bounds
            (3, 80, 4, "minecraft:emerald_block"),   # outside Y bounds
            (4, 65, 20, "minecraft:emerald_block"),  # outside Z bounds
        ]
    })
    markers = marker_blocks_in_region(
        world, [Area(0, 15, 0, 15)], (64, 79), lambda _done, _total: None,
    )

    assert markers == {
        "minecraft:gold_block": [(1, 64, 2)],
        "minecraft:diamond_block": [],
        "minecraft:emerald_block": [],
    }


def test_areas_that_overlap_find_each_marker_once():
    world = _SectionMarkerWorld({(0, 0, 4): [(5, 64, 5, "minecraft:gold_block")], (1, 0, 4): [(20, 64, 5, "minecraft:gold_block")]})
    searched = []
    markers = marker_blocks_in_region(
        world, [Area(0, 15, 0, 15), Area(0, 31, 0, 15)], (64, 79), lambda *step: searched.append(step),
    )

    assert markers["minecraft:gold_block"] == [(5, 64, 5), (20, 64, 5)]
    assert searched == [(1, 2), (2, 2)]


class _SignWorld:
    def __init__(self, *signs):
        self.signs = [
            {"id": "minecraft:oak_sign", "x": x, "y": y, "z": z, "front_text": {"messages": [text]}} for x, y, z, text in signs
        ]

    def load_chunk(self, cx, cz):
        return {"block_entities": self.signs} if (cx, cz) == (0, 0) else None


def test_a_sign_is_read_one_block_above_its_emerald():
    world = _SignWorld((4, 70, 8, "stack: 9"), (5, 71, 8, "stack: 8"), (4, 71, 8, '{"text":"stack: 2-5"}'))

    assert markers.sign_text_above(world, (4, 70, 8)) == "stack: 2-5"
    assert markers.sign_text_above(world, (4, 71, 8)) == ""


@pytest.mark.parametrize("text, stack", [
    ("stack: 3", [3, 3]), ("Stack : 5 - 2", [2, 5]), ("02_big_2x2_I", None), ("", None),
])
def test_a_signs_stack_is_one_count_or_a_range(text, stack):
    assert markers.parse_stack(text) == stack


# --- marker parsing: cuboid leaf persistence ------------------------------

class _FixedBlockWorld:
    """Returns a fixed (name, props) for every column, ignoring coordinates."""

    def __init__(self, name, props):
        self._name = name
        self._props = props

    def block(self, x, y, z):
        return self._name, (dict(self._props) if self._props else None)

    def load_chunk(self, cx, cz):
        return None  # no block entities in this fake


def test_grown_leaves_forced_persistent():
    world = _FixedBlockWorld("minecraft:cherry_leaves", {"distance": "7", "persistent": "false"})
    # A 1x1x1 cuboid -> cells[0][0][0] is the one block state string.
    cells, _block_entities = extract_cuboid(world, (0, 0, 0, 0, 0, 0))
    assert cells[0][0][0] == "minecraft:cherry_leaves[distance=7,persistent=true]"


# --- world preview bounds -------------------------------------------------

class WorldPreviewTests(unittest.TestCase):
    def test_region_world_bounds_uses_region_file_coordinates(self):
        with tempfile.TemporaryDirectory() as tempdir:
            region_dir = Path(tempdir)
            for name in ("r.-1.-1.mca", "r.-1.0.mca", "r.0.-1.mca"):
                (region_dir / name).write_bytes(b"")

            self.assertEqual(render_topdown.world_bounds(render_topdown._region_coords(region_dir)), (-512, 511, -512, 511))


def test_empty_region_files_far_away_dont_stretch_the_map(tmp_path):
    (tmp_path / "region").mkdir()
    (tmp_path / "region" / "r.0.0.mca").write_bytes(_region({(0, 0): (2, zlib.compress(_nbt(_modern())))}))
    (tmp_path / "region" / "r.0.515.mca").write_bytes(bytes(8192))
    (tmp_path / "region" / "r.-9.0.mca").write_bytes(b"")

    image, meta = render_topdown.render_topdown_preview(tmp_path)

    assert image.size == (512, 512) and meta == {"x0": 0, "x1": 511, "z0": 0, "z1": 511, "step": 1}


def test_topdown_preview_shows_the_picture_so_far_while_it_draws(monkeypatch):
    from citygen.paths import DEFAULT_WORLD

    monkeypatch.setattr(render_topdown, "PARTIAL_EVERY_SECONDS", 0)   # a snapshot after every row but the last
    snapshots = []
    image, meta = render_topdown.render_topdown_preview(DEFAULT_WORLD, on_partial=lambda im, m: snapshots.append((im.size, m)))

    assert snapshots
    assert all(size == image.size and m == meta for size, m in snapshots)
    assert image.mode == "RGBA" and image.getchannel("A").getextrema() == (0, 255)   # no world: transparent


@pytest.mark.parametrize("size", [2048, 400, 40])   # every block, every 3rd, and steps longer than a chunk
def test_the_map_shows_each_columns_surface_block(monkeypatch, size):
    from citygen.paths import DEFAULT_WORLD

    monkeypatch.setattr(render_topdown, "MAX_PREVIEW_SIZE", size)
    image, meta = render_topdown.render_topdown_preview(DEFAULT_WORLD)
    world, step = World(DEFAULT_WORLD), meta["step"]
    seen = 0
    for px in range(0, image.width, max(1, image.width // 23)):
        for pz in range(0, image.height, max(1, image.height // 23)):
            x, z = meta["x0"] + px * step, meta["z0"] + pz * step
            surface = next((name for name in (world.block(x, y, z)[0] for y in range(319, -65, -1)) if not is_air(name)), None)
            expected = (*block_color(surface), 255) if surface else render_topdown.EMPTY
            assert image.getpixel((px, pz)) == expected, (x, z)
            seen += surface is not None
    assert seen


def test_the_progress_counts_rows_with_no_regions_and_a_picture_so_far_has_only_finished_rows(monkeypatch, tmp_path):
    from citygen.paths import DEFAULT_WORLD

    source = Path(World(DEFAULT_WORLD).region_dir)
    (tmp_path / "region").mkdir()
    for name in ("r.0.0.mca", "r.0.2.mca"):      # no region at z 1
        shutil.copy(source / "r.0.0.mca", tmp_path / "region" / name)
    monkeypatch.setattr(render_topdown, "PARTIAL_EVERY_SECONDS", 0)
    monkeypatch.setattr(render_topdown, "PROGRESS_EVERY_SECONDS", 0)
    progress, pictures = [], []
    image, _meta = render_topdown.render_topdown_preview(
        tmp_path, on_progress=lambda *at: progress.append(at), on_partial=lambda im, _m: pictures.append(np.array(im)),
    )

    assert progress == [(done, 96) for done in range(1, 97)]
    final = np.array(image)
    for done, picture in enumerate(pictures, start=1):
        assert (picture[:done * 16] == final[:done * 16]).all() and not picture[done * 16:].any()


if __name__ == "__main__":
    unittest.main()
