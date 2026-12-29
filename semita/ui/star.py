"""The star that marks an event of the schedule as a favourite."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from semita.ui import icons  # noqa: E402


class StarButton(Gtk.Button):
    """`toggle(event)` runs for a tap; whoever keeps the favourites answers
    with show_favourite(). The shape of the star and the name for screen
    readers tell the state. `label`: a word next to the star."""

    def __init__(self, event, favourite, toggle, label="", **properties):
        # A tap does not take the focus: the page would scroll to it.
        super().__init__(focus_on_click=False, valign=Gtk.Align.CENTER, **properties)
        if label:
            self.set_child(Adw.ButtonContent(label=label))
        self.connect("clicked", lambda *_: toggle(event))
        self.show_favourite(favourite)

    def show_favourite(self, favourite):
        self.favourite = favourite
        content = self.get_child()
        with_icon = content if isinstance(content, Adw.ButtonContent) else self
        with_icon.set_icon_name(icons.star(favourite))
        name = "Remove from Favorites" if favourite else "Add to Favorites"
        self.set_tooltip_text(name)
        self.update_property([Gtk.AccessibleProperty.LABEL], [name])
