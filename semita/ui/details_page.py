"""Everything about one place."""

from functools import partial

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402
from phosh_toolkit import closing  # noqa: E402
from phosh_toolkit import widgets as toolkit  # noqa: E402
from phosh_toolkit.headline import Headline  # noqa: E402

from semita.api import follow  # noqa: E402
from semita.api.models import WebLink  # noqa: E402
from semita.ui import icons, texts  # noqa: E402
from semita.ui.widgets import CONTENT_WIDTH, PlaceRow, RouteButtons, bar, icon_button  # noqa: E402
from semita.venue.facts import shown_rows  # noqa: E402

MEMBERS = 50


class DetailsPage(Adw.NavigationPage):
    """`chosen(place)` runs when a place on the page is tapped,
    `open_link(url)` for its web page."""

    def __init__(self, place, client, venue, chosen, open_link):
        super().__init__(title="Details")
        self._place = place
        self._venue = venue
        self._chosen = chosen
        self._open_link = open_link
        head = Headline(48)
        head.set_state(icons.for_place(place), "accent", place.title, place.subtitle)
        self._groups = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        self._groups.append(head)
        self._waiting = toolkit.spinner()
        self._groups.append(self._waiting)
        self._parts = []
        self._banner = Adw.Banner(button_label="Try Again")
        self._banner.connect("button-clicked", lambda *_: self._load(client))
        scrolled = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            child=Adw.Clamp(
                child=self._groups,
                maximum_size=CONTENT_WIDTH,
                margin_top=12,
                margin_bottom=24,
                margin_start=12,
                margin_end=12,
            ),
        )
        header = Adw.HeaderBar()
        header.pack_end(icon_button("edit-copy-symbolic", "Copy Link", "win.copy-place-link"))
        view = Adw.ToolbarView(content=scrolled, bottom_bar_style=Adw.ToolbarStyle.RAISED)
        view.add_top_bar(header)
        view.add_top_bar(self._banner)
        view.add_bottom_bar(bar(RouteButtons()))
        self.set_child(view)
        self._load(client)

    def _load(self, client):
        self._banner.set_revealed(False)
        self._waiting.set_visible(not self._parts)
        follow(partial(client.details, self._place.id), self._arrived)

    def _arrived(self, details, error, _final):
        if closing.closed(self):
            return
        self._waiting.set_visible(False)
        if error is not None:
            self._banner.set_title(texts.problem(error))
            self._banner.set_revealed(True)
            if self._parts:
                return
        while self._parts:
            self._groups.remove(self._parts.pop())
        rows = shown_rows(details) if details else []
        self._add_facts([(label, value) for label, value in rows if isinstance(value, str)])
        links = [value for _, value in rows if isinstance(value, WebLink)]
        if details and details.external_url:
            links.insert(0, details.external_url)
        self._add_links(links)
        for label, value in rows:
            if isinstance(value, tuple):
                self._add_places(label, value)
        self._add_members()

    def _add(self, group):
        self._groups.append(group)
        self._parts.append(group)

    def _add_facts(self, facts):
        if not facts:
            return
        group = Adw.PreferencesGroup()
        for label, value in facts:
            row = Adw.ActionRow(
                title=label, subtitle=value, use_markup=False, subtitle_selectable=True
            )
            row.add_css_class("property")
            group.add(row)
        self._add(group)

    def _add_links(self, links):
        if not links:
            return
        group = Adw.PreferencesGroup(title="Links")
        for link in links:
            row = Adw.ActionRow(
                title=texts.capitalised(link.title), use_markup=False, activatable=True
            )
            row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
            row.connect("activated", lambda _row, url: self._open_link(url), link.url)
            group.add(row)
        self._add(group)

    def _add_places(self, label, links):
        """Places the app knows; others the server does not let search."""
        self._list(label, [self._venue.by_id[k.id] for k in links if k.id in self._venue.by_id])

    def _add_members(self):
        members = self._venue.members(self._place)
        group = self._list("Places", members[:MEMBERS])
        if len(members) > MEMBERS:
            group.set_description(f"The first {MEMBERS} of {len(members)}, all are on the map")

    def _list(self, title, places):
        if not places:
            return None
        group = Adw.PreferencesGroup(title=GLib.markup_escape_text(title))
        for place in places:
            row = PlaceRow(place)
            row.connect("activated", lambda row: self._chosen(row.place))
            group.add(row)
        self._add(group)
        return group
