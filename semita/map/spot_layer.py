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
        self._icons = {}  # name → paintable

    def set_spots(self, spots):
        self._spots = {}
        for spot in spots:
            self._spots.setdefault(spot.level, []).append(spot)

    def boxes(self, level):
        """The room the spots need, for label_choice.choose()."""
        size = RADIUS
        return [(spot.x, spot.y, -size, -size, size, size) for spot in self._spots.get(level, ())]

    def draw(self, snapshot, view, level, palette):
        fill = Gsk.FillRule.WINDING
        for spot in self._spots.get(level, ()):
            x, y = view.to_widget(spot.x, spot.y)
            if not (-RADIUS < x < view.width + RADIUS and -RADIUS < y < view.height + RADIUS):
                continue
            snapshot.append_fill(circle(x, y, RADIUS), fill, palette.on_accent)
            snapshot.append_fill(circle(x, y, RADIUS - BORDER), fill, palette.accent)
            icon = self._icon(spot.icon)
            if icon is None:
                snapshot.append_fill(circle(x, y, 4), fill, palette.on_accent)
                continue
            snapshot.save()
            snapshot.translate(Graphene.Point().init(round(x - ICON / 2), round(y - ICON / 2)))
            icon.snapshot_symbolic(snapshot, ICON, ICON, [palette.on_accent])
            snapshot.restore()

    def _icon(self, name):
        if name is None:
            return None
        if name not in self._icons:
            theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
            # Twice the size: sharp on a phone's screen as well.
            self._icons[name] = (
                theme.lookup_icon(name, None, ICON, 2, Gtk.TextDirection.NONE, 0)
                if theme.has_icon(name)
                else None
            )
        return self._icons[name]
