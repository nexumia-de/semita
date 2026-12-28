"""The map widget: tiles of one level with names, route, pins and position.

How to use it: docs/map-widget.md.
"""

import math
from dataclasses import dataclass, replace

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, GObject, Gtk  # noqa: E402

from semita.map import tiles  # noqa: E402
from semita.map.drawing import Palette  # noqa: E402
from semita.map.gestures import Gestures  # noqa: E402
from semita.map.label_layer import LabelLayer  # noqa: E402
from semita.map.loader import TileLoader  # noqa: E402
from semita.map.motion import Motion  # noqa: E402
from semita.map.overlay_layer import OverlayLayer  # noqa: E402
from semita.map.overlays import Outline  # noqa: E402
from semita.map.spot_layer import SpotLayer  # noqa: E402
from semita.map.tile_layer import TileLayer, decode  # noqa: E402
from semita.map.viewport import Insets, Viewport  # noqa: E402

# The zoom for a single place when nothing else is known; the web client's.
PLACE_ZOOM = 3
# Pixels a tap may miss a route line by.
REACH = 22
# Pixels reveal() keeps between a place and the edge.
REVEAL = 24


@dataclass(frozen=True)
class Level:
    id: int
    short_label: str
    title: str
    altitude: float = 0


class MapView(Adw.Bin):
    """`fetch(url, renew)` is Client.tile_reply or the like (loader.py); it
    is called in worker threads. `bounds` and `initial_bounds` are (left,
    bottom, right, top) in metres, `levels` the main levels."""

    __gtype_name__ = "SemitaMapView"
    __gsignals__ = {
        # x and y in metres, level id
        "tapped": (GObject.SignalFlags.RUN_FIRST, None, (float, float, int)),
        "long-pressed": (GObject.SignalFlags.RUN_FIRST, None, (float, float, int)),
        "level-changed": (GObject.SignalFlags.RUN_FIRST, None, (int,)),
        # The user or the app went elsewhere: anything but follow() and zooming.
        "moved": (GObject.SignalFlags.RUN_FIRST, None, ()),
    }

    def __init__(
        self,
        *,
        tile_base,
        fetch,
        bounds,
        levels,
        initial_bounds=None,
        initial_level=None,
        theme=tiles.DEFAULT_THEME,
    ):
        super().__init__(
            hexpand=True,
            vexpand=True,
            focusable=True,
            overflow=Gtk.Overflow.HIDDEN,
            accessible_role=Gtk.AccessibleRole.IMG,
            css_classes=["semita-map"],
        )
        if not levels:
            raise ValueError("a map needs at least one level")
        self.levels = sorted(levels, key=lambda level: level.altitude)
        ids = [level.id for level in self.levels]
        self._level = initial_level if initial_level in ids else ids[0]
        self._bounds = tuple(bounds)
        self._insets = Insets()
        self.view = Viewport(0, 0, 0, 0, 0)
        # What to show once the size is known: a function of a viewport.
        self._at_start = lambda view: view.fitting(initial_bounds or bounds, self._insets)
        self._started = None  # that function and the view it gave
        # Nothing in the map may hold it, or it is never freed
        # (phosh-toolkit docs/closed-pages.md).
        this = self.weak_ref()

        def redraw():
            if (view := this()) is not None:
                view.queue_draw()

        self._loader = TileLoader(
            fetch,
            lambda tile: tiles.tile_url(tile_base, tile, theme),
            decode,
            lambda: GLib.idle_add(redraw),
        )
        self._tiles = TileLayer(self._loader, self._bounds)
        self._labels = LabelLayer(self)
        self._overlays = OverlayLayer()
        self._spots = SpotLayer()
        self._swatches = self._add_swatches()
        self.motion = Motion(self)
        self._gestures = Gestures(self)
        self.connect("unmap", _stop_loading)
        self._describe()

    def _add_swatches(self):
        """Invisible widgets whose text colour the style sheet sets: the
        way to a colour of the current style."""
        box = Gtk.Box(visible=False)
        swatches = []
        for name in Palette._fields:
            swatches.append(Gtk.Label(css_classes=[f"semita-map-{name.replace('_', '-')}"]))
            box.append(swatches[-1])
        self.set_child(box)
        return swatches

    def _describe(self):
        title = next(level.title for level in self.levels if level.id == self._level)
        self.update_property([Gtk.AccessibleProperty.LABEL], [f"Map, {title}"])

    # Level and view

    @property
    def level(self):
        return self._level

    def set_level(self, level):
        """Another floor, the same place. Ids of other levels are ignored."""
        if self._show_level(level):
            self.emit("moved")

    def _show_level(self, level):
        if level == self._level or level not in [known.id for known in self.levels]:
            return False
        self._level = level
        self._describe()
        self.queue_draw()
        self.emit("level-changed", level)
        return True

    def set_insets(self, top=0, right=0, bottom=0, left=0):
        """Pixels covered by other widgets; centre_on and fit avoid them."""
        self._insets = Insets(top, right, bottom, left)

    def centre_on(self, x, y, level=None, zoom=None):
        """Fly to a place. Keeps the zoom unless one is given."""
        if level is not None:
            self._show_level(level)
        self.emit("moved")
        self._centre(x, y, zoom)

    def follow(self, x, y, level, zoom=None):
        """Like centre_on(), for a place that moves: the only way to move
        the map that does not emit "moved"."""
        self._show_level(level)
        self._centre(x, y, zoom)

    def _centre(self, x, y, zoom):
        self._go(
            lambda view: view.centred(x, y, PLACE_ZOOM if zoom is None else zoom, self._insets),
            lambda view: view.centred(x, y, view.zoom if zoom is None else zoom, self._insets),
        )

    def fit(self, bounds, level=None):
        """Fly to an area (left, bottom, right, top); a small one is not
        shown larger than a single place."""
        if level is not None:
            self._show_level(level)
        self.emit("moved")

        def target(view):
            return view.fitting(bounds, self._insets, PLACE_ZOOM)

        self._go(target, target)

    def reveal(self, x, y):
        """Move just as far as needed to show the pin at a place whole and
        clear of the insets."""
        if self._at_start:
            return
        view = self.view
        px, py = view.to_widget(x, y)
        inset = self._insets
        left, right = inset.left + REVEAL, view.width - inset.right - REVEAL
        # The pin stands on its place.
        top, bottom = inset.top + 2 * REVEAL, view.height - inset.bottom - REVEAL
        dx = max(left - px, 0) + min(right - px, 0)
        dy = max(top - py, 0) + min(bottom - py, 0)
        if dx or dy:
            self.emit("moved")
            self.motion.fly(view, view.panned(dx, dy).clamped(self._bounds))

    def _go(self, at_start, target):
        if self._at_start:
            self._at_start = at_start
            self.queue_draw()
        else:
            self.motion.fly(self.view, target(self.view).clamped(self._bounds))

    def limited(self, zoom):
        return self.view.limited(zoom, self._bounds)

    def set_view(self, view):
        """Set the view at once, within the map."""
        self.view = replace(view, width=self.view.width, height=self.view.height).clamped(
            self._bounds
        )
        self.queue_draw()

    def pinched(self, x, y, zoom, factor, px, py):
        """The place x, y stays under the fingers' middle px, py."""
        # The limit first: past it the map must not slide away.
        zoom = self.limited(zoom + math.log2(factor))
        self.set_view(self.view.placing(x, y, zoom, px, py))

    def reload(self):
        """The map changed on the server: ask for the tiles again."""
        self._loader.reload()

    def retry_now(self):
        """The network is back: ask for the tiles that failed at once."""
        self._loader.retry_now()

    # Overlays

    def set_markers(self, markers):
        self._overlays.markers = tuple(markers)
        self.queue_draw()

    def set_spots(self, spots):
        """overlays.Spot for each of many places shown at once."""
        self._spots.set_spots(spots)
        self.queue_draw()

    def set_route(self, lines):
        self._overlays.set_route(lines)
        self.queue_draw()

    def set_highlight(self, level=None, geometry=None):
        """Outline a GeoJSON geometry in metres, or nothing."""
        self._overlays.outline = Outline.from_geojson(level, geometry) if geometry else None
        self.queue_draw()

    def set_position(self, position):
        """An overlays.Position, or None."""
        self._overlays.position = position
        self.queue_draw()

    def set_labels(self, labels):
        self._labels.set_labels(labels)
        self.queue_draw()

    # Input, from gestures.py

    def tapped_at(self, px, py):
        x, y = self.view.to_map(px, py)
        link = self._overlays.link_at(self.view, self._level, x, y, REACH)
        if link is not None:
            self.set_level(link)
        else:
            self.emit("tapped", x, y, self._level)

    def pressed_long_at(self, px, py):
        self.emit("long-pressed", *self.view.to_map(px, py), self._level)

    # Drawing

    def do_snapshot(self, snapshot):
        width, height = self.get_width(), self.get_height()
        if width <= 0 or height <= 0:
            return
        if (width, height) != (self.view.width, self.view.height):
            start = self._at_start
            if start is None and self._started and self._started[1] == self.view:
                # A window may be drawn once before the compositor sizes it.
                start = self._started[0]
            self.view = replace(self.view, width=width, height=height)
            if start:
                self.view = start(self.view)
                self._at_start = None
            self.view = self.view.clamped(self._bounds)
            self._started = (start, self.view) if start else None
        view, level = self.view, self._level
        surface = self.get_native().get_surface()
        palette = Palette(*(swatch.get_color() for swatch in self._swatches))
        self._tiles.draw(snapshot, view, level, surface.get_scale())
        self._overlays.draw_below_labels(snapshot, view, level, palette)
        taken = [*self._overlays.marker_boxes(level), *self._spots.boxes(level)]
        self._labels.draw(snapshot, view, level, palette, taken)
        self._spots.draw(snapshot, view, level, palette)
        self._overlays.draw_above_labels(snapshot, view, level, palette)


def _stop_loading(view):
    view._loader.request(())
