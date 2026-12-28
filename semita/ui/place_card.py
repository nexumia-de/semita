"""The chosen place below the map."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from semita.ui import icons  # noqa: E402
from semita.ui.widgets import RouteButtons, icon_button, text  # noqa: E402


class PlaceCard(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._icon = Gtk.Image(accessible_role=Gtk.AccessibleRole.PRESENTATION)
        self._title = text("heading", lines=2)
        self._subtitle = text("caption", "dim-label", lines=2)
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        words.append(self._title)
        words.append(self._subtitle)
        content = Gtk.Box(spacing=12)
        content.append(self._icon)
        content.append(words)
        content.append(Gtk.Image(icon_name="go-next-symbolic", css_classes=["dim-label"]))
        details = Gtk.Button(
            child=content,
            hexpand=True,
            tooltip_text="Details",
            action_name="win.place-details",
            css_classes=["flat"],
        )
        top = Gtk.Box(spacing=6)
        top.append(details)
        top.append(
            icon_button(
                "window-close-symbolic", "Close Place", "win.close-place", css_classes=["flat"]
            )
        )
        self.append(top)
        self._when = text("caption", "dim-label")
        self._what = text()
        coming = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        coming.append(self._when)
        coming.append(self._what)
        line = Gtk.Box(spacing=12)
        line.append(Gtk.Image(icon_name="semita-schedule-symbolic"))
        line.append(coming)
        line.append(Gtk.Image(icon_name="go-next-symbolic", css_classes=["dim-label"]))
        self.schedule = Gtk.Button(
            child=line,
            tooltip_text="Schedule of This Place",
            action_name="win.place-schedule",
            css_classes=["flat"],
            visible=False,
        )
        self.append(self.schedule)
        self.append(RouteButtons())

    def show_place(self, place):
        self._icon.set_from_icon_name(icons.for_place(place))
        self._title.set_label(place.title)
        self._subtitle.set_label(place.subtitle)
        self._subtitle.set_visible(bool(place.subtitle))

    def show_coming(self, coming):
        """`coming`: (when, event or None) of ui/times.py for a place with
        events, shown as the way to its timeline; None for any other."""
        self.schedule.set_visible(coming is not None)
        if coming is not None:
            when, event = coming
            self._when.set_label(when if event else "All events are over")
            self._what.set_label(event.title if event else "Schedule")
