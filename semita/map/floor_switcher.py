"""One button per level, the highest on top, over the map."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk  # noqa: E402
from phosh_toolkit.widgets import weakly  # noqa: E402


class FloorSwitcher(Gtk.ScrolledWindow):
    """Follows and sets the level of a MapView. Put it into the overlay of
    the map; it takes only the room it needs and scrolls when there are
    more levels than fit."""

    __gtype_name__ = "SemitaFloorSwitcher"

    def __init__(self, map_view):
        super().__init__(
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            propagate_natural_height=True,
            halign=Gtk.Align.END,
            valign=Gtk.Align.END,
            css_classes=["semita-floors"],
            visible=len(map_view.levels) > 1,
        )
        self._map = map_view.weak_ref()
        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, accessible_role=Gtk.AccessibleRole.GROUP
        )
        box.update_property([Gtk.AccessibleProperty.LABEL], ["Levels"])
        self.buttons = {}
        group = None
        for level in reversed(map_view.levels):
            button = Gtk.ToggleButton(
                label=level.short_label,
                tooltip_text=level.title,
                group=group,
                css_classes=["flat", "numeric"],
                active=level.id == map_view.level,
            )
            button.update_property([Gtk.AccessibleProperty.LABEL], [level.title])
            button.connect("toggled", weakly(self._toggled), level.id)
            group = group or button
            self.buttons[level.id] = button
            box.append(button)
        self.set_child(box)
        map_view.connect("level-changed", weakly(self._level_changed))

    def _level_changed(self, _map, level):
        self.buttons[level].set_active(True)

    def _toggled(self, button, level):
        map_view = self._map()
        if button.get_active() and map_view is not None:
            map_view.set_level(level)
