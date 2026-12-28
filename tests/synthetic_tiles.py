"""Synthetic map tiles for tests: plain coloured PNGs that say nothing
about the real map. Real tiles are 257x257 px (docs/tiles.md)."""

import functools
import re

from semita.api.fetch import Reply
from tests.png import rgb_png

SIZE = 257


@functools.lru_cache(64)
def tile_png(level, zoom, x, y, size=SIZE):
    """One RGB tile: a colour that depends on its position, a white
    border and a black square in the top left corner."""
    fill = bytes((60 + level * 53 % 180, 60 + (x * 37 + zoom * 11) % 180, 60 + y * 41 % 180))
    rows = []
    for row in range(size):
        line = bytearray()
        for column in range(size):
            if row < 16 and column < 16:
                line += b"\0\0\0"
            elif row in (0, size - 1) or column in (0, size - 1):
                line += b"\xff\xff\xff"
            else:
                line += fill
        rows.append(bytes(line))
    return rgb_png(rows, size)


def tile_reply(url, _renew=False):
    """The `fetch` of a MapView for URLs of real tiles."""
    numbers = re.search(r"/(\d+)/(-?\d+)/(-?\d+)/(-?\d+)/0\.png$", url).groups()
    return Reply(tile_png(*map(int, numbers)), True)
