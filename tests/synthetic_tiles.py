"""Synthetic map tiles for tests: plain coloured PNGs that say nothing
about the real map. Real tiles are 257x257 px (docs/tiles.md)."""

import functools
import re
import struct
import zlib

from semita.api.fetch import Reply

SIZE = 257


def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


@functools.lru_cache(64)
def tile_png(level, zoom, x, y, size=SIZE):
    """One RGB tile: a colour that depends on its position, a white
    border and a black square in the top left corner."""
    fill = bytes((60 + level * 53 % 180, 60 + (x * 37 + zoom * 11) % 180, 60 + y * 41 % 180))
    rows = []
    for row in range(size):
        line = bytearray(b"\0")  # filter type none
        for column in range(size):
            if row < 16 and column < 16:
                line += b"\0\0\0"
            elif row in (0, size - 1) or column in (0, size - 1):
                line += b"\xff\xff\xff"
            else:
                line += fill
        rows.append(bytes(line))
    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(b"".join(rows)))
        + _chunk(b"IEND", b"")
    )


def tile_reply(url, _renew=False):
    """The `fetch` of a MapView for URLs of real tiles."""
    numbers = re.search(r"/(\d+)/(-?\d+)/(-?\d+)/(-?\d+)/0\.png$", url).groups()
    return Reply(tile_png(*map(int, numbers)), True)
