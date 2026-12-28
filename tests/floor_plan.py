"""Draws the floor plan of the invented venue (demo_venue.py) as map tiles."""

import functools

from tests.demo_venue import BUILDINGS, DOORS, FITTINGS, ROOMS
from tests.png import rgb_png

SIZE = 257  # pixels, one more than a tile covers (docs/tiles.md)
WALL = 0.5  # metres

OUTSIDE = "#dfe3da"
FLOOR = "#fbfaf7"
WALLS = "#77767b"
COLOURS = {
    "area": "#f9e7a8",
    "food": "#fbd3ae",
    "hall": "#c9dcf5",
    "help": "#f6c6c4",
    "quiet": "#d9e8c8",
    "service": "#e3e1de",
    "stairs": "#cfcbd6",
    "workshop": "#dccbf0",
}


@functools.lru_cache(256)
def tile_png(level, zoom, x, y):
    """The tile `x`, `y` of the level with this id."""
    scale = 2**zoom  # pixels per metre
    left, top = x * 256 / scale, -y * 256 / scale
    shapes = []
    for (x1, y1, x2, y2), colour in _shapes(level):
        columns = round((x1 - left) * scale), round((x2 - left) * scale)
        rows = round((top - y2) * scale), round((top - y1) * scale)
        if columns[1] > 0 and columns[0] < SIZE and rows[1] > 0 and rows[0] < SIZE:
            shapes.append((max(0, columns[0]), min(SIZE, columns[1]), *rows, colour))
    return rgb_png(_rows(shapes), SIZE)


def _rows(shapes):
    """Rows between the edges of the shapes are all the same."""
    edges = {0, SIZE}
    for _left, _right, first, last, _colour in shapes:
        edges.update(edge for edge in (first, last) if 0 < edge < SIZE)
    edges = sorted(edges)
    for start, end in zip(edges, edges[1:], strict=False):
        row = bytearray(bytes.fromhex(OUTSIDE[1:]) * SIZE)
        for left, right, first, last, colour in shapes:
            if first <= start < last:
                row[left * 3 : right * 3] = bytes.fromhex(colour[1:]) * (right - left)
        for _ in range(end - start):
            yield bytes(row)


def _shapes(level):
    """(box, colour) from the bottom to the top of the drawing."""
    for box in BUILDINGS.get(level, ()):
        yield _wider(box, WALL), WALLS
        yield _wider(box, -WALL), FLOOR
    rooms = [room for room in ROOMS if room.level == level]
    for room in rooms:
        if room.kind != "area":
            yield _wider(room.box, WALL / 2), WALLS
    for room in rooms:
        yield (room.box if room.kind == "area" else _wider(room.box, -WALL / 2)), COLOURS[room.kind]
    for box, colour in FITTINGS.get(level, ()):
        yield box, colour
    for box in DOORS.get(level, ()):
        yield box, FLOOR


def _wider(box, by):
    x1, y1, x2, y2 = box
    return x1 - by, y1 - by, x2 + by, y2 + by
