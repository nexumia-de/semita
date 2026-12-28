"""Asks for the tiles of the visible part and draws them."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib  # noqa: E402

from semita.map import tiles  # noqa: E402
from semita.map.drawing import rect  # noqa: E402


def decode(data):
    return Gdk.Texture.new_from_bytes(GLib.Bytes.new(data))


class TileLayer:
    def __init__(self, loader, bounds):
        self._loader = loader
        self._bounds = bounds

    def draw(self, snapshot, view, level, scale):
        """`scale`: device pixels per pixel."""
        zoom = tiles.zoom_for(view.zoom, scale)
        visible = tiles.covering(level, zoom, view.area, self._bounds)
        # A few coarse tiles first: something to see until the others come.
        coarse = tiles.covering(level, tiles.MIN_ZOOM, view.area, self._bounds)
        # Without network finer tiles than the downloaded ones fail.
        instead = [t for tile in visible if (t := self._coarser(tile))]
        self._loader.request(dict.fromkeys(coarse + visible + instead))
        waiting = []
        for tile in visible:
            texture = self._loader.get(tile)
            if texture:
                _draw(snapshot, texture, _box(view, tile, scale))
            else:
                waiting.append(tile)
        for tile in waiting:
            self._placeholder(snapshot, view, tile, scale)

    def _coarser(self, tile):
        """The finest tile to ask for in place of one that fails."""
        found = None
        while tile and self._loader.failing(tile) and self._loader.get(tile) is None:
            tile = found = tile.parent()
        return found

    def _placeholder(self, snapshot, view, tile, scale):
        """The same place from a coarser tile, below finer ones that are
        still there from before zooming out."""
        box = _box(view, tile, scale)
        coarser = tile.parent()
        while coarser:
            texture = self._loader.get(coarser)
            if texture:
                snapshot.push_clip(rect(*box))
                _draw(snapshot, texture, _box(view, coarser, scale))
                snapshot.pop()
                break
            coarser = coarser.parent()
        for finer in tile.children():
            texture = self._loader.get(finer)
            if texture:
                _draw(snapshot, texture, _box(view, finer, scale))


def _box(view, tile, scale):
    """(x, y, width, height) with edges on whole device pixels: equal for
    neighbours, so nothing shines through between them."""
    left, bottom, right, top = tile.bounds()
    x0, y0 = view.to_widget(left, top)
    x1, y1 = view.to_widget(right, bottom)
    x0, y0, x1, y1 = (round(edge * scale) / scale for edge in (x0, y0, x1, y1))
    return x0, y0, x1 - x0, y1 - y0


def _draw(snapshot, texture, box):
    x, y, width, height = box
    ratio = tiles.image_ratio(texture.get_width())
    snapshot.append_texture(texture, rect(x, y, width * ratio, height * ratio))
