"""Which names fit on the map at a zoom. Without GTK."""

import math

# Free pixels between two names, and the size of a cell of the search grid.
GAP = 4
CELL = 96


def in_order(labels):
    """As the web client: names of the coarsest zoom first, then large ones."""
    return sorted(labels, key=lambda label: (_or(label.min_zoom, -10), -label.font_size))


def choose(labels, zoom, size_of, taken=()):
    """The labels to draw, from labels sorted with in_order().

    `size_of(label)` gives (width, height) in pixels; `taken` are markers
    as (x, y, left, top, right, bottom): metres, then pixels around them.
    The choice does not depend on the visible part, so names do not come
    and go while the map is dragged."""
    scale = 2**zoom
    cells = {}
    for x, y, *box in taken:
        px, py = x * scale, -y * scale
        _claim(cells, (px + box[0], py + box[1], px + box[2], py + box[3]))
    shown = [label for label in labels if _or(label.min_zoom, -10) <= zoom]
    # Names of large areas give way once their parts have names.
    first = [label for label in shown if _or(label.max_zoom, 10) > zoom]
    rest = [label for label in reversed(shown) if _or(label.max_zoom, 10) <= zoom]
    chosen = []
    for label in first + rest:
        width, height = size_of(label)
        px, py = label.x * scale, -label.y * scale
        box = (
            px - width / 2 - GAP,
            py - height / 2 - GAP,
            px + width / 2 + GAP,
            py + height / 2 + GAP,
        )
        if _is_free(cells, box):
            _claim(cells, box)
            chosen.append(label)
    return chosen


def _or(value, default):
    return default if value is None else value


def _cells(box):
    for column in range(math.floor(box[0] / CELL), math.floor(box[2] / CELL) + 1):
        for row in range(math.floor(box[1] / CELL), math.floor(box[3] / CELL) + 1):
            yield column, row


def _claim(cells, box):
    for cell in _cells(box):
        cells.setdefault(cell, []).append(box)


def _is_free(cells, box):
    return not any(
        box[0] < other[2] and other[0] < box[2] and box[1] < other[3] and other[1] < box[3]
        for cell in _cells(box)
        for other in cells.get(cell, ())
    )
