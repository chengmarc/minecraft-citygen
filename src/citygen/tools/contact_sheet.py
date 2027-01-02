"""Contact sheets: a labelled grid of rendered asset thumbnails."""

from __future__ import annotations

import os

from PIL import Image, ImageDraw, ImageFont

_COLUMNS = range(7, 13)   # how many a row may have
_CELL_SIZE = 200   # as SHEET_CELL in gui/static/viewer/viewer.js
_THUMB_PAD = 8     # horizontal clearance between a thumbnail and its cell edge
_LABEL_ROOM = 28   # what the label takes of a cell's height
# The sheet is transparent, so it sits on whatever shows it (the app's sky canvas). The labels are dark with a white
# outline, readable on a light background or a dark one.
_LABEL = (42, 34, 26, 255)
_LABEL_OUTLINE = (255, 255, 255, 255)


def _label_font():
    """Bold Arial when available, then Arial, then Pillow's built-in font."""
    for name in ("arialbd.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, 13)
        except OSError:
            pass
    return ImageFont.load_default()


def sheet_grid(count):
    """The ``(columns, rows)`` of ``count`` pieces: the columns that leave the fewest gaps at the end, and of those the
    nearest to 10."""
    columns = min(_COLUMNS, key=lambda columns: (-count % columns, abs(columns - 10)))
    return columns, max(1, -(-count // columns))


def write_contact(images, out, on_progress):
    """Grid ``(label, image path)`` pairs onto one sheet and save it to ``out``; thumbnails shrink to fit.
    ``on_progress(n)`` as the ``n``-th thing is done: each thumbnail, then the sheet."""
    columns, rows = sheet_grid(len(images))
    sheet = Image.new("RGBA", (columns * _CELL_SIZE, rows * _CELL_SIZE))
    draw = ImageDraw.Draw(sheet)
    font = _label_font()
    for index, (label, path) in enumerate(images):
        row, column = divmod(index, columns)
        x0, y0 = column * _CELL_SIZE, row * _CELL_SIZE
        with Image.open(path) as image:
            scale = min((_CELL_SIZE - _THUMB_PAD * 2) / image.width, (_CELL_SIZE - _LABEL_ROOM) / image.height, 1.0)
            size = max(1, int(image.width * scale)), max(1, int(image.height * scale))
            thumb = image.resize(size, Image.Resampling.LANCZOS)
        sheet.alpha_composite(thumb, (x0 + (_CELL_SIZE - thumb.width) // 2, y0 + _CELL_SIZE - thumb.height - 6))
        draw.text((x0 + 6, y0 + 5), label, fill=_LABEL, font=font, stroke_width=2, stroke_fill=_LABEL_OUTLINE)
        on_progress(index + 1)
    sheet.save(out)
    on_progress(len(images) + 1)


def render_contact_sheet(items, render_item, output_dir, contact_sheet, progress):
    """Render each of the list ``items`` to ``<name>.png`` in ``output_dir``, then their contact sheet.

    ``render_item(item)`` returns ``(name, image)``. ``progress(completed, total, detail)`` names each piece once its PNG
    is saved, so the app can show it as it lands.
    """
    os.makedirs(output_dir, exist_ok=True)
    images = []
    total = len(items) * 2 + 1
    progress(0, total, None)   # before the first (slowest) item, so the bar shows movement
    for index, item in enumerate(items, start=1):
        name, image = render_item(item)
        path = os.path.join(output_dir, f"{name}.png")
        image.save(path)
        images.append((name, path))
        progress(index, total, name)
    write_contact(images, contact_sheet, lambda done: progress(len(items) + done, total, None))
