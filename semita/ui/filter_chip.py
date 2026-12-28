"""Over the map: which categories it is filtered by, and the way out."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Pango  # noqa: E402

from semita.ui import icons  # noqa: E402
from semita.ui.widgets import icon_button  # noqa: E402

ICON = "semita-categories-symbolic"


class FilterChip(Gtk.Box):
    """Hidden while nothing is chosen. A tap opens the categories, the
    cross clears them."""

    def __init__(self):
        super().__init__(
            halign=Gtk.Align.START,
            valign=Gtk.Align.START,
            margin_start=12,
            margin_top=12,
            margin_end=12,
            visible=False,
            css_classes=["semita-filter"],
        )
        self._icon = Gtk.Image(accessible_role=Gtk.AccessibleRole.PRESENTATION)
        self._label = Gtk.Label(ellipsize=Pango.EllipsizeMode.END, max_width_chars=22)
        content = Gtk.Box(spacing=8)
        content.append(self._icon)
        content.append(self._label)
        self.append(
            Gtk.Button(
                child=content,
                tooltip_text="Categories",
                action_name="win.categories",
                css_classes=["flat"],
            )
        )
        self.append(
            icon_button(
                "window-close-symbolic",
                "Show All Places",
                "win.clear-categories",
                css_classes=["flat"],
            )
        )

    @property
    def text(self):
        return self._label.get_label()

    def show_categories(self, categories):
        self.set_visible(bool(categories))
        if not categories:
            return
        one = len(categories) == 1
        self._label.set_label(categories[0].title if one else f"{len(categories)} Categories")
        self._icon.set_from_icon_name((icons.for_spot(categories[0]) if one else None) or ICON)
