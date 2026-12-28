"""The visible part of the map: metres to widget pixels and back.

Map coordinates are metres with y up, widget coordinates logical pixels
with y down. At zoom z one metre is 2^z pixels.
"""

import math
from dataclasses import dataclass, replace
from typing import NamedTuple

from semita.map import tiles

# The web client's limit too; finer than the finest tiles, which are scaled.
MAX_ZOOM = 6
# Part of the widget that may show the outside of the map at an edge.
OVERHANG = 0.4
FIT_MARGIN = 24


class Insets(NamedTuple):
    """Pixels at the widget's edges covered by other widgets."""

    top: float = 0
    right: float = 0
    bottom: float = 0
    left: float = 0


NOTHING_COVERED = Insets()


@dataclass(frozen=True)
class Viewport:
    x: float
    y: float
    zoom: float
    width: float
    height: float

    @property
    def scale(self):
        """Pixels per metre."""
        return 2**self.zoom

    @property
    def area(self):
        """(left, bottom, right, top) in metres."""
        half_width, half_height = self.width / 2 / self.scale, self.height / 2 / self.scale
        return self.x - half_width, self.y - half_height, self.x + half_width, self.y + half_height

    def to_widget(self, x, y):
        return (
            (x - self.x) * self.scale + self.width / 2,
            (self.y - y) * self.scale + self.height / 2,
        )

    def to_map(self, px, py):
        return (
            self.x + (px - self.width / 2) / self.scale,
            self.y - (py - self.height / 2) / self.scale,
        )

    def panned(self, dx, dy):
        """The map moved with a finger by dx, dy pixels."""
        return replace(self, x=self.x - dx / self.scale, y=self.y + dy / self.scale)

    def zoomed(self, zoom, px, py):
        """Another zoom; the place at pixel px, py stays there."""
        x, y = self.to_map(px, py)
        return self.placing(x, y, zoom, px, py)

    def placing(self, x, y, zoom, px, py):
        """The view at `zoom` that shows the place x, y at pixel px, py."""
        scale = 2**zoom
        return replace(
            self,
            x=x - (px - self.width / 2) / scale,
            y=y + (py - self.height / 2) / scale,
            zoom=zoom,
        )

    def centred(self, x, y, zoom, insets=NOTHING_COVERED):
        """Shows x, y in the middle of what `insets` leave free."""
        return self.placing(
            x,
            y,
            zoom,
            (self.width + insets.left - insets.right) / 2,
            (self.height + insets.top - insets.bottom) / 2,
        )

    def fitting(self, bounds, insets=NOTHING_COVERED, max_zoom=MAX_ZOOM):
        """Shows all of `bounds` in what `insets` leave free."""
        left, bottom, right, top = bounds
        free_width = self.width - insets.left - insets.right - 2 * FIT_MARGIN
        free_height = self.height - insets.top - insets.bottom - 2 * FIT_MARGIN
        scale = min(
            max(1, free_width) / max(right - left, 1e-3),
            max(1, free_height) / max(top - bottom, 1e-3),
        )
        zoom = min(max_zoom, math.log2(scale))
        return self.centred((left + right) / 2, (bottom + top) / 2, zoom, insets)

    def limited(self, zoom, bounds):
        """The nearest allowed zoom: no further out than the whole map (or
        the coarsest tiles)."""
        whole = min(
            max(1, self.width - 2 * FIT_MARGIN) / (bounds[2] - bounds[0]),
            max(1, self.height - 2 * FIT_MARGIN) / (bounds[3] - bounds[1]),
        )
        lowest = min(MAX_ZOOM, max(tiles.MIN_ZOOM, math.log2(whole)))
        return min(MAX_ZOOM, max(lowest, zoom))

    def clamped(self, bounds):
        """The nearest view that stays within the map: an allowed zoom, the
        map's edges at most OVERHANG away from the widget's."""
        zoom = self.limited(self.zoom, bounds)
        reach = (0.5 - OVERHANG) / 2**zoom
        return replace(
            self,
            x=_between(self.x, bounds[0], bounds[2], self.width * reach),
            y=_between(self.y, bounds[1], bounds[3], self.height * reach),
            zoom=zoom,
        )

    def towards(self, other, t):
        """The view at `t` (0…1) of a flight to `other`. While zooming, the
        middle moves so that the picture grows around one fixed place."""
        zoom = self.zoom + (other.zoom - self.zoom) * t
        whole = 1 - 2 ** (self.zoom - other.zoom)
        part = (1 - 2 ** (self.zoom - zoom)) / whole if abs(whole) > 1e-6 else t
        return replace(
            self,
            x=self.x + (other.x - self.x) * part,
            y=self.y + (other.y - self.y) * part,
            zoom=zoom,
        )


def _between(value, low, high, reach):
    low, high = low + reach, high - reach
    return (low + high) / 2 if low > high else min(high, max(low, value))
