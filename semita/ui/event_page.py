"""Everything about one event of the schedule."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Pango  # noqa: E402
from phosh_toolkit.headline import Headline  # noqa: E402

from semita.ui import icons, times  # noqa: E402
from semita.ui.star import StarButton  # noqa: E402
from semita.ui.widgets import CONTENT_WIDTH, bar  # noqa: E402


class EventPage(Adw.NavigationPage):
    """`favourite` and `toggle(event)` are those of an EventRow. `place`:
    where it is on the map, or None. `show_place(place)` leads there,
    `open_link(url)` to the event's web page."""

    def __init__(self, event, favourite, toggle, place, show_place, open_link):
        super().__init__(title="Event")
        self.event = event
        head = Headline(48)
        head.set_state("semita-schedule-symbolic", "accent", event.title, event.subtitle)
        groups = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        groups.append(head)
        facts = Adw.PreferencesGroup()
        where = " ".join(event.room.split())
        if place is not None and place.title.casefold() != where.casefold():
            where = f"{where} ({place.title})"
        for label, value in (
            ("Time", times.span(event)),
            ("Place", where),
            ("By", ", ".join(event.people)),
            ("Track", event.track),
            ("Kind", event.kind if event.kind.casefold() != "other" else ""),
            ("Language", event.language),
        ):
            if value:
                row = Adw.ActionRow(title=label, subtitle=value, use_markup=False)
                row.add_css_class("property")
                facts.add(row)
        groups.append(facts)
        if event.abstract:
            about = Gtk.Label(label=event.abstract, xalign=0, wrap=True)
            about.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
            groups.append(about)
        if event.url:
            links = Adw.PreferencesGroup()
            row = Adw.ActionRow(title="Open Web Page", activatable=True)
            row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
            row.connect("activated", lambda *_: open_link(event.url))
            links.add(row)
            groups.append(links)
        scrolled = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            child=Adw.Clamp(
                child=groups,
                maximum_size=CONTENT_WIDTH,
                margin_top=12,
                margin_bottom=24,
                margin_start=12,
                margin_end=12,
            ),
        )
        view = Adw.ToolbarView(content=scrolled, bottom_bar_style=Adw.ToolbarStyle.RAISED)
        view.add_top_bar(Adw.HeaderBar())
        self.star = StarButton(event, favourite, toggle, "Favorite", hexpand=True)
        buttons = Gtk.Box(spacing=6, homogeneous=True)
        buttons.append(self.star)
        if place is not None:
            content = Adw.ButtonContent(icon_name=icons.PLACE, label="Show on Map")
            self.map_button = Gtk.Button(child=content, css_classes=["suggested-action"])
            self.map_button.connect("clicked", lambda *_: show_place(place))
            buttons.append(self.map_button)
        view.add_bottom_bar(bar(buttons))
        self.set_child(view)

    def show_favourite(self, event, favourite):
        """`event` became a favourite or is none any more."""
        if event.id == self.event.id:
            self.star.show_favourite(favourite)
