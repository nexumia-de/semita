"""The button over the map that leads to the user's position."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from semita.position import State  # noqa: E402
from semita.ui import texts  # noqa: E402


class LocateButton(Gtk.Button):
    """Runs the action `win.locate`; the icon and the name tell the state."""

    def __init__(self):
        super().__init__(action_name="win.locate", css_classes=["semita-locate"])

    def show_state(self, locator, following):
        if locator.state is State.OFF:
            icon, label = "off", "Show My Position"
        elif locator.state is State.LOCATED:
            icon = "follow" if following else "on"
            label = "Following My Position" if following else "Go to My Position"
        elif locator.state is State.SEARCHING:
            icon, label = "search", "Searching for My Position"
        else:
            icon, label = "none", texts.no_position(locator)
        self.set_icon_name(f"semita-locate-{icon}-symbolic")
        self.set_tooltip_text(label)
        self.update_property([Gtk.AccessibleProperty.LABEL], [label])
