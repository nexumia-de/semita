"""How the server cuts the map into tiles: numbering, size, zoom range, URL.

Everything taken from the server's source but not yet checked with real
tiles is in this module and nowhere else (docs/tiles.md); a correction
after that check belongs here.
"""

import math
from typing import NamedTuple

# A tile covers this many pixels of the map at its own zoom.
TILE_PX = 256
# Its picture has one more pixel at the right and at the bottom.
IMAGE_PX = 257
MIN_ZOOM = -2
MAX_ZOOM = 5
# 0 is the server's default theme.
DEFAULT_THEME = 0


class Tile(NamedTuple):
    level: int
    zoom: int
    x: int
    y: int

    def bounds(self):
        """(left, bottom, right, top) in metres, without the extra pixel."""
        size = metres(self.zoom)
        left, top = self.x * size, -self.y * size
        return left, top - size, left + size, top

    def parent(self):
        """The tile of the next coarser zoom that contains this one."""
        if self.zoom <= MIN_ZOOM:
            return None
        return Tile(self.level, self.zoom - 1, self.x // 2, self.y // 2)

    def children(self):
        """The four tiles of the next finer zoom, none at the finest."""
        if self.zoom >= MAX_ZOOM:
            return []
        x, y = self.x * 2, self.y * 2
        return [Tile(self.level, self.zoom + 1, x + i, y + j) for j in (0, 1) for i in (0, 1)]


def metres(zoom):
    """Edge length of a tile."""
    return TILE_PX / 2**zoom


def tile_at(level, zoom, x, y):
    """The tile that contains a point; y points up, tile rows down."""
    size = metres(zoom)
    return Tile(level, zoom, math.floor(x / size), math.floor(-y / size))


def covering(level, zoom, area, bounds):
    """The tiles for the part of `area` inside the map's `bounds`, the
    nearest to the middle of `area` first. Both are (left, bottom, right,
    top) in metres; the server answers 404 outside its bounds."""
    left, bottom = max(area[0], bounds[0]), max(area[1], bounds[1])
    right, top = min(area[2], bounds[2]), min(area[3], bounds[3])
    if left >= right or bottom >= top:
        return []
    size = metres(zoom)
    columns = range(math.floor(left / size), math.ceil(right / size))
    rows = range(math.floor(-top / size), math.ceil(-bottom / size))
    middle_x = (area[0] + area[2]) / 2 / size - 0.5
    middle_y = -(area[1] + area[3]) / 2 / size - 0.5
    return sorted(
        (Tile(level, zoom, x, y) for y in rows for x in columns),
        key=lambda tile: (tile.x - middle_x) ** 2 + (tile.y - middle_y) ** 2,
    )


def zoom_for(zoom, scale):
    """The tile zoom for a map zoom on a screen with `scale` device pixels
    per pixel: at most one step finer, more would mean four times the
    requests again for little gain."""
    return min(MAX_ZOOM, max(MIN_ZOOM, round(zoom + min(1, math.log2(max(1, scale))))))


def image_ratio(image_px):
    """How much of a tile's edge its picture covers: a little more than 1,
    so that neighbours overlap. Tiles without content may have no extra
    pixel."""
    return IMAGE_PX / TILE_PX if image_px == IMAGE_PX else 1.0


def tile_url(base, tile, theme=DEFAULT_THEME):
    return f"{base.rstrip('/')}/{tile.level}/{tile.zoom}/{tile.x}/{tile.y}/{theme}.png"
