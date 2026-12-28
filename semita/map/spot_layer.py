"""Draws many places at once as small discs with an icon: what a filter
by category shows."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Graphene, Gsk, Gtk  # noqa: E402

from semita.map.drawing import circle  # noqa: E402

RADIUS, BORDER, ICON = 12, 2, 14


class SpotLayer:
    def __init__(self):
        self._spots = {}  # level → spots
        self._discs = {}  # icon name → render node
        self._colours = None

    def set_spots(self, spots):
        self._spots = {}
        for spot in spots:
            self._spots.setdefault(spot.level, []).append(spot)

    def boxes(self, level):
        """The room the spots need, for label_choice.choose()."""
        size = RADIUS
        return [(spot.x, spot.y, -size, -size, size, size) for spot in self._spots.get(level, ())]

    def draw(self, snapshot, view, level, palette):
        colours = palette.accent.to_string(), palette.on_accent.to_string()
        if colours != self._colours:
            self._colours = colours
            self._discs.clear()
        for spot in self._spots.get(level, ()):
            x, y = view.to_widget(spot.x, spot.y)
            if -RADIUS < x < view.width + RADIUS and -RADIUS < y < view.height + RADIUS:
                snapshot.save()
                snapshot.translate(Graphene.Point().init(round(x), round(y)))
                snapshot.append_node(self._disc(spot.icon, palette))
                snapshot.restore()

    def _disc(self, name, palette):
        """A category can have hundreds of places: each disc is drawn once."""
        if name not in self._discs:
            snapshot, fill = Gtk.Snapshot(), Gsk.FillRule.WINDING
            snapshot.append_fill(circle(0, 0, RADIUS), fill, palette.on_accent)
            snapshot.append_fill(circle(0, 0, RADIUS - BORDER), fill, palette.accent)
            icon = self._icon(name)
            if icon is None:
                snapshot.append_fill(circle(0, 0, 4), fill, palette.on_accent)
            else:
                snapshot.translate(Graphene.Point().init(-ICON / 2, -ICON / 2))
                icon.snapshot_symbolic(snapshot, ICON, ICON, [palette.on_accent])
            self._discs[name] = snapshot.to_node()
        return self._discs[name]

    def _icon(self, name):
        """The paintable, or None for a plain dot."""
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        if name is None or not theme.has_icon(name):
            return None
        # Twice the size: sharp on a phone's screen as well.
        return theme.lookup_icon(name, None, ICON, 2, Gtk.TextDirection.NONE, 0)
