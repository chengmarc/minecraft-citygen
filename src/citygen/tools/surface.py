"""The colours of a chunk's surface, straight from its NBT bytes: what the region map is drawn from.

A map needs one block a column out of whole chunks, and thousands of chunks, so nothing is parsed into objects: one
compiled pass over the bytes finds the sections, and they're searched from the top down for each column's first block
that isn't air. It runs without the GIL, so chunks can be drawn on several threads at once.

The chunk's own heightmap isn't used: many worlds have none, or, from the tools that make and convert worlds, a wrong one.

It reads every Anvil chunk there has been, and a world can hold several kinds, as the game only converts a chunk when
someone goes there:

- MC 1.18 on: ``sections``, each with ``block_states`` (``palette``, ``data``);
- 1.13 to 1.17: ``Level.Sections``, each with ``Palette`` and ``BlockStates``, whose indexes, before 1.16, could run from
  one long into the next;
- 1.2 to 1.12: ``Level.Sections``, each with numbered blocks: ``Blocks``, ``Data``, ``Add`` (tools/legacy_blocks.py).
"""

from __future__ import annotations

import numpy as np
from numba import njit

from citygen.tools.blocks import AIR_BLOCKS, block_color, COLORS, UNKNOWN_BLOCK_RGBA
from citygen.tools.legacy_blocks import legacy_names

_END, _BYTE, _SHORT, _INT, _LONG = 0, 1, 2, 3, 4
_BYTE_ARRAY, _STRING, _LIST, _COMPOUND, _INT_ARRAY, _LONG_ARRAY = 7, 8, 9, 10, 11, 12
# Bytes a value of each tag takes, or an element of each array tag; 0 for the rest.
_SIZES = np.array([0, 1, 2, 4, 8, 4, 8, 1, 0, 0, 0, 4, 8], dtype=np.int64)
_MAX_DEPTH = 512   # the format's own limit

# --- Block name -> colour, as an open-addressed table of name hashes (64-bit FNV-1a) the compiled code can read

_FNV_START, _FNV_PRIME = 0xCBF29CE484222325, 0x100000001B3
_SLOTS = 1 << 13


def _name_hash(name):
    value = _FNV_START
    for byte in name.encode():
        value = ((value ^ byte) * _FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
    return value


def _color_table():
    colors = {name: (*rgb, 255) for name, rgb in COLORS.items()}
    colors.update({name: (0, 0, 0, 0) for name in AIR_BLOCKS})
    # The minecraft: a name leaves out is implied.
    colors.update({name.removeprefix("minecraft:"): rgba for name, rgba in list(colors.items())})
    assert len(colors) < _SLOTS // 2
    hashes = np.zeros(_SLOTS, dtype=np.uint64)   # 0: a free slot
    rgba = np.zeros((_SLOTS, 4), dtype=np.uint8)
    for name, color in colors.items():
        value = _name_hash(name)
        slot = value % _SLOTS
        while hashes[slot]:
            slot = (slot + 1) % _SLOTS
        hashes[slot], rgba[slot] = value, color
    return hashes, rgba


_HASHES, _RGBA = _color_table()
_UNKNOWN = np.array((*UNKNOWN_BLOCK_RGBA, 255), dtype=np.uint8)


def _legacy_table():
    """The colour of each numbered block, at ``number * 16 + data value``; mods' numbers go up to 4095."""
    rgba = np.full((4096 * 16, 4), (*UNKNOWN_BLOCK_RGBA, 255), dtype=np.uint8)
    for number, value, name in legacy_names():
        rgba[number * 16 + value] = (0, 0, 0, 0) if name in AIR_BLOCKS else (*block_color(name), 255)
    return rgba


_LEGACY = _legacy_table()


# --- NBT, big-endian. Bounds are checked: bytes that end too soon raise IndexError.


@njit(cache=True, nogil=True, boundscheck=True)
def _uint(buf, pos, size):
    value = np.uint64(0)
    for i in range(size):
        value = (value << np.uint64(8)) | np.uint64(buf[pos + i])
    return value


@njit(cache=True, nogil=True, boundscheck=True)
def _length(buf, pos):
    """A list's or an array's length: a negative one counts as none, as in the game."""
    return max(0, np.int64(np.int32(np.uint32(_uint(buf, pos, 4)))))


@njit(cache=True, nogil=True, boundscheck=True)
def _number(buf, pos, tag):
    value = _uint(buf, pos, _SIZES[tag])
    if tag == _BYTE:
        return np.int64(np.int8(np.uint8(value)))
    if tag == _SHORT:
        return np.int64(np.int16(np.uint16(value)))
    if tag == _INT:
        return np.int64(np.int32(np.uint32(value)))
    return np.int64(value)


@njit(cache=True, nogil=True, boundscheck=True)
def _named(buf, pos):
    """The tag at ``pos`` as (type, where its name starts, where its value starts)."""
    tag = np.int64(buf[pos])
    if tag == _END:
        return tag, pos + 1, pos + 1
    return tag, pos + 3, pos + 3 + np.int64(_uint(buf, pos + 1, 2))


@njit(cache=True, nogil=True, boundscheck=True)
def _is(buf, start, end, name):
    if end - start != len(name):
        return False
    for i in range(len(name)):
        if buf[start + i] != name[i]:
            return False
    return True


@njit(cache=True, nogil=True, boundscheck=True)
def _skip(buf, pos, tag):
    """Where the value of type ``tag`` at ``pos`` ends."""
    kinds = np.empty(_MAX_DEPTH, dtype=np.int64)   # what each open list holds; _END for an open compound
    left = np.empty(_MAX_DEPTH, dtype=np.int64)    # the elements it has left
    depth = 0
    while True:
        if tag == _STRING:
            pos += 2 + np.int64(_uint(buf, pos, 2))
        elif tag == _COMPOUND:
            kinds[depth] = _END
            depth += 1
        elif tag == _LIST:
            kind, count = np.int64(buf[pos]), _length(buf, pos + 1)
            pos += 5
            if kind != _END and count:
                if 0 < kind <= _LONG + 2:          # numbers: all at once
                    pos += count * _SIZES[kind]
                else:
                    kinds[depth], left[depth] = kind, count
                    depth += 1
        elif tag == _BYTE_ARRAY or tag == _INT_ARRAY or tag == _LONG_ARRAY:
            pos += 4 + _length(buf, pos) * _SIZES[tag]
        else:
            pos += _SIZES[tag]                     # an unknown tag raises
        # What comes next: a compound's next tag, or a list's next element.
        while True:
            if depth == 0:
                return pos
            if kinds[depth - 1] == _END:
                tag, _start, pos = _named(buf, pos)
                if tag != _END:
                    break
                depth -= 1
            elif left[depth - 1]:
                left[depth - 1] -= 1
                tag = kinds[depth - 1]
                break
            else:
                depth -= 1


# --- A chunk


@njit(cache=True, nogil=True, boundscheck=True)
def _name_color(buf, start, end, hashes, rgba, unknown, out):
    value = np.uint64(_FNV_START)
    for i in range(start, end):
        value = (value ^ np.uint64(buf[i])) * np.uint64(_FNV_PRIME)
    slot = np.int64(value & np.uint64(_SLOTS - 1))
    while hashes[slot]:
        if hashes[slot] == value:
            out[:] = rgba[slot]
            return
        slot = (slot + 1) & (_SLOTS - 1)
    out[:] = unknown


@njit(cache=True, nogil=True, boundscheck=True)
def _palette_colors(buf, pos, hashes, rgba, unknown):
    """The colour of each entry of the palette (a list of compounds) at ``pos``."""
    count = _length(buf, pos + 1)
    pos += 5
    if count > len(buf) - pos:
        raise IndexError
    colors = np.zeros((count, 4), dtype=np.uint8)
    for i in range(count):
        while True:
            tag, name, pos = _named(buf, pos)
            if tag == _END:
                break
            if tag == _STRING and _is(buf, name, pos, b"Name"):
                start = pos + 2
                end = start + np.int64(_uint(buf, pos, 2))
                _name_color(buf, start, end, hashes, rgba, unknown, colors[i])
            pos = _skip(buf, pos, tag)
    return colors


# What's kept of each section: its Y, and where each of these starts in the bytes, or -1.
_Y, _PALETTE, _INDEXES, _BLOCKS, _DATA, _ADD = 0, 1, 2, 3, 4, 5


@njit(cache=True, nogil=True, boundscheck=True)
def _read_section(buf, pos, section):
    """Fill in ``section`` from the compound at ``pos``; returns where it ends."""
    depth = 0   # 1 inside block_states, which holds what the section itself used to
    while True:
        tag, name, pos = _named(buf, pos)
        if tag == _END:
            if depth == 0:
                return pos
            depth -= 1
            continue
        if tag == _COMPOUND and depth == 0 and _is(buf, name, pos, b"block_states"):
            depth += 1
            continue
        if _BYTE <= tag <= _LONG:
            if depth == 0 and _is(buf, name, pos, b"Y"):
                section[_Y] = _number(buf, pos, tag)
        elif tag == _LIST:
            if buf[pos] == _COMPOUND and (_is(buf, name, pos, b"palette") or _is(buf, name, pos, b"Palette")):
                section[_PALETTE] = pos
        elif tag == _LONG_ARRAY:
            if _is(buf, name, pos, b"data") or _is(buf, name, pos, b"BlockStates"):
                section[_INDEXES] = pos
        elif tag == _BYTE_ARRAY:
            if _is(buf, name, pos, b"Blocks"):
                section[_BLOCKS] = pos
            elif _is(buf, name, pos, b"Data"):
                section[_DATA] = pos
            elif _is(buf, name, pos, b"Add"):
                section[_ADD] = pos
        pos = _skip(buf, pos, tag)


@njit(cache=True, nogil=True, boundscheck=True)
def _read_sections(buf):
    """Every section of the chunk, in no order."""
    sections = np.empty((0, 6), dtype=np.int64)
    _tag, _name, pos = _named(buf, 0)
    depth = 1   # 2 inside Level, which holds what the chunk itself does now
    while depth:
        tag, name, pos = _named(buf, pos)
        if tag == _END:
            depth -= 1
        elif tag == _COMPOUND and depth == 1 and _is(buf, name, pos, b"Level"):
            depth += 1
        elif tag == _LIST and buf[pos] == _COMPOUND and (_is(buf, name, pos, b"sections") or _is(buf, name, pos, b"Sections")):
            count = _length(buf, pos + 1)
            pos += 5
            if count > len(buf) - pos:
                raise IndexError
            found = np.full((count, 6), -1, dtype=np.int64)
            for i in range(count):
                pos = _read_section(buf, pos, found[i])
            if count:                              # a converted chunk can have what's left of its Level too
                sections = found
        else:
            pos = _skip(buf, pos, tag)
    return sections


@njit(cache=True, nogil=True, boundscheck=True)
def _nibble(buf, start, index):
    byte = np.int64(buf[start + 4 + (index >> 1)])
    return byte >> 4 if index & 1 else byte & 15


@njit(cache=True, nogil=True, boundscheck=True)
def _draw(buf, image, top, left, first_x, first_z, step, hashes, rgba, unknown, legacy):
    sections = _read_sections(buf)

    # The columns still looking for their surface: each one's number in the chunk, and its pixel.
    columns = np.empty((256, 3), dtype=np.int64)
    looking = 0
    for iz, z in enumerate(range(first_z, 16, step)):
        for ix, x in enumerate(range(first_x, 16, step)):
            columns[looking, 0], columns[looking, 1], columns[looking, 2] = z * 16 + x, top + iz, left + ix
            looking += 1

    for i in np.argsort(-sections[:, _Y]):
        if looking == 0:
            return
        section = sections[i]
        numbered = section[_BLOCKS] >= 0
        indexes = section[_INDEXES]
        bits = per_long = 0
        if numbered:
            colors = legacy
            if _length(buf, section[_BLOCKS]) < 4096:
                raise IndexError
        elif section[_PALETTE] >= 0:
            colors = _palette_colors(buf, section[_PALETTE], hashes, rgba, unknown)
            if not colors[:, 3].any():             # nothing but air
                continue
            bits = 4
            while (len(colors) - 1) >> bits:
                bits += 1
            per_long = 64 // bits
            if indexes >= 0:
                longs = _length(buf, indexes)
                if longs < (4096 + per_long - 1) // per_long:
                    if longs != 64 * bits:
                        raise IndexError
                    per_long = 0                   # packed end to end, from one long into the next
        else:
            continue

        still = 0
        for c in range(looking):
            column = columns[c, 0]
            found = False
            for y in range(15, -1, -1):
                block = y * 256 + column
                if numbered:
                    entry = np.int64(buf[section[_BLOCKS] + 4 + block]) << 4
                    if section[_ADD] >= 0:
                        entry |= _nibble(buf, section[_ADD], block) << 12
                    if section[_DATA] >= 0:
                        entry |= _nibble(buf, section[_DATA], block)
                elif indexes < 0:
                    entry = np.int64(0)
                else:
                    if per_long:
                        long, shift = block // per_long, block % per_long * bits
                    else:
                        long, shift = block * bits >> 6, block * bits & 63
                    packed = _uint(buf, indexes + 4 + long * 8, 8) >> np.uint64(shift)
                    if shift + bits > 64:
                        packed |= _uint(buf, indexes + 12 + long * 8, 8) << np.uint64(64 - shift)
                    entry = np.int64(packed & np.uint64((1 << bits) - 1))
                if colors[entry, 3]:
                    image[columns[c, 1], columns[c, 2]] = colors[entry]
                    found = True
                    break
            if not found:
                columns[still] = columns[c]
                still += 1
        looking = still


def draw_surface(nbt, image, top=0, left=0, first_x=0, first_z=0, step=1):
    """Draw the chunk whose uncompressed NBT is ``nbt`` into ``image`` (rows of RGBA pixels, north at the top) from pixel
    (``top``, ``left``) on: one for every ``step``-th column, the first (``first_x``, ``first_z``) in the chunk. Where a
    column has no block but air, a transparent ``image`` stays so."""
    try:
        _draw(np.frombuffer(nbt, dtype=np.uint8), image, top, left, first_x, first_z, step,
              _HASHES, _RGBA, _UNKNOWN, _LEGACY)
    except IndexError as exc:
        raise ValueError("A chunk is damaged.") from exc


def warm_up():
    """Compile the pass over a chunk now (or load it from numba's cache on disk) instead of on the first map."""
    draw_surface(b"\x0a\x00\x00\x00", np.zeros((16, 16, 4), dtype=np.uint8))   # a chunk with nothing in it
