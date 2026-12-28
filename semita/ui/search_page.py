"""Search for a place: to show it on the map, or as an end of a route."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402
from phosh_toolkit import widgets as toolkit  # noqa: E402

from semita.ui.widgets import CONTENT_WIDTH, PlaceRow, bar  # noqa: E402

RESULTS = 40


class SearchPage(Adw.NavigationPage):
    """`venue()` gives the current Venue, `recent()` ids of the last used
    places; `chosen(place)` runs once a place is tapped. `position`: the
    user's, offered first, or None."""

    def __init__(self, title, venue, recent, chosen, text="", position=None):
        super().__init__(title=title)
        self._venue = venue
        self._recent = recent
        self._chosen = chosen
        self._position = position
        self._entry = Gtk.SearchEntry(placeholder_text="Room, assembly, toilets…", hexpand=True)
        self._entry.set_text(text)
        self._entry.connect("search-changed", self._search)
        self._entry.connect("activate", self._enter)
        self._entry.connect("stop-search", self._escape)
        self._rows = []
        self._results = Gtk.ListBox(
            selection_mode=Gtk.SelectionMode.NONE,
            valign=Gtk.Align.START,
            css_classes=["boxed-list"],
        )
        self._results.connect("row-activated", self._activated)
        self._ideas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        # States of one page, without a way back between them.
        self._states = Gtk.Stack(vhomogeneous=False)
        self._states.add_named(self._results, "results")
        self._states.add_named(self._ideas, "ideas")
        self._states.add_named(
            Adw.StatusPage(
                icon_name="system-search-symbolic",
                title="No Places Found",
                description="Try a different search",
            ),
            "nothing",
        )
        self._states.add_named(toolkit.loading_page(), "loading")
        self._scrolled = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            vexpand=True,
            child=Adw.Clamp(
                child=self._states,
                maximum_size=CONTENT_WIDTH,
                margin_top=12,
                margin_bottom=12,
                margin_start=12,
                margin_end=12,
            ),
        )
        view = Adw.ToolbarView(content=self._scrolled)
        view.add_top_bar(Adw.HeaderBar())
        view.add_bottom_bar(bar(self._entry))
        self.set_child(view)
        # At once for what is typed on, and again after the slide, which
        # moves the focus.
        self.connect("map", self._focus_entry)
        self.connect("shown", self._focus_entry)
        self.venue_changed()

    def _focus_entry(self, *_):
        """Typing is all this page is for, so the keyboard may open."""
        self._entry.grab_focus()
        self._entry.set_position(-1)

    def venue_changed(self):
        """The places arrived or are new ones."""
        self._fill_ideas()
        self._search()

    def _fill_ideas(self):
        while (child := self._ideas.get_first_child()) is not None:
            self._ideas.remove(child)
        venue = self._venue()
        recent = [venue.by_id[known] for known in self._recent() if known in venue.by_id]
        here = [self._position] if self._position else []
        for title, places in (("", here), ("Recent", recent), ("Categories", venue.categories)):
            if not places:
                continue
            group = Adw.PreferencesGroup(title=title)
            for place in places:
                row = PlaceRow(place)
                row.connect("activated", self._row_activated)
                group.add(row)
            self._ideas.append(group)

    def _search(self, *_):
        text = self._entry.get_text().strip()
        index = self._venue().index
        if index is None:
            state = "loading"
        elif not text:
            state = "ideas"
        else:
            state = "results" if self._show(index.search(text, RESULTS)) else "nothing"
        self._states.set_visible_child_name(state)
        self._scrolled.get_vadjustment().set_value(0)

    def _show(self, places):
        """Fill the rows there are: making new ones at each letter would be
        slow on a phone."""
        while len(self._rows) < len(places):
            self._rows.append(PlaceRow())
            self._results.append(self._rows[-1])
        for row, place in zip(self._rows, places, strict=False):
            row.show_place(place)
        for number, row in enumerate(self._rows):
            row.set_visible(number < len(places))
        return places

    def _enter(self, _entry):
        """The first result, for keyboards. The entry reports changes a
        moment late: search again for what is typed now."""
        self._search()
        if self._states.get_visible_child_name() == "results":
            self._chosen(self._rows[0].place)

    def _escape(self, _entry):
        if self._entry.get_text():
            self._entry.set_text("")
        else:
            self.activate_action("navigation.pop")

    def _activated(self, _list, row):
        self._chosen(row.place)

    def _row_activated(self, row):
        self._chosen(row.place)
