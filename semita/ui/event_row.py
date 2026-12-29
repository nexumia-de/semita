"""One event in the timeline of the schedule."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from semita.ui import icons, times  # noqa: E402
from semita.ui.sliding_row import SlidingRow  # noqa: E402
from semita.ui.star import StarButton  # noqa: E402
from semita.ui.widgets import icon_button, text  # noqa: E402


class EventRow(SlidingRow):
    """`favourite`: whether the user marked it; `toggle(event)` runs for the
    star and for a swipe to the left (swipe.py). `place`: where it is on the
    map, or None; `show_place(place)` runs for the button that leads there,
    which is left out without it."""

    def __init__(self, event, now, favourite, toggle, place=None, show_place=None):
        super().__init__(activatable=True)
        self.event = event
        self.star = StarButton(event, favourite, toggle, css_classes=["flat", "semita-row-button"])
        self._toggle = toggle
        start = Gtk.Label(label=times.clock(event.start), xalign=0, css_classes=["numeric"])
        end = Gtk.Label(
            label=times.clock(event.end), xalign=0, css_classes=["numeric", "caption", "dim-label"]
        )
        when = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, margin_end=6)
        when.append(start)
        when.append(end)
        title = text(lines=3, label=event.title)
        where = text("caption", "dim-label", lines=2, label=_where(event, now))
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, spacing=2)
        words.append(title)
        words.append(where)
        content = Gtk.Box(spacing=6, margin_top=10, margin_bottom=10, margin_start=14, margin_end=8)
        content.append(when)
        content.append(words)
        if event.runs_at(now):
            # Bold and the word "Now"; no colour, the accent is dark on dark.
            start.add_css_class("heading")
        elif event.end <= now:
            title.add_css_class("dim-label")
        if place is not None and show_place is not None:
            button = icon_button(
                icons.PLACE, "Show on Map", css_classes=["flat", "semita-row-button"]
            )
            button.connect("clicked", lambda *_: show_place(place))
            content.append(button)
        content.append(self.star)
        self.set_child(content)

    def follow(self, distance, counts):
        """Behind the row is the star as it will be when the finger lets go."""
        self.slide(distance, icons.star(self.star.favourite != counts), counts)

    def let_go(self, counts):
        self.slide_back()
        if counts:
            self._toggle(self.event)


def _where(event, now):
    """ "Now · Hall 1 · Security"; rooms come with tabs and line breaks,
    and "other" is no kind worth a word."""
    kind = event.track or (event.kind if event.kind.casefold() != "other" else "")
    parts = ["Now" if event.runs_at(now) else "", " ".join(event.room.split()), kind]
    return " · ".join(part for part in parts if part)
