"""Choose the categories whose places the map shows."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from semita.ui.widgets import CONTENT_WIDTH, PlaceRow, bar  # noqa: E402


class CategoriesPage(Adw.NavigationPage):
    """`venue()` gives the current Venue; `filters` is the Filters, whose
    choice a tap on a row changes at once."""

    def __init__(self, venue, filters):
        super().__init__(title="Categories")
        self._venue = venue
        self._filters = filters
        self._checks = {}  # id of a category → its row and check mark
        self._list = Gtk.ListBox(
            selection_mode=Gtk.SelectionMode.NONE,
            valign=Gtk.Align.START,
            css_classes=["boxed-list"],
        )
        self._list.connect("row-activated", self._activated)
        # States of one page, without a way back between them.
        self._states = Gtk.Stack(vhomogeneous=False)
        self._states.add_named(self._list, "list")
        self._states.add_named(
            Adw.StatusPage(
                icon_name="semita-categories-symbolic",
                title="No Categories",
                description="This map does not group its places",
            ),
            "nothing",
        )
        scrolled = Gtk.ScrolledWindow(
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
        buttons = Gtk.Box(spacing=6, homogeneous=True)
        buttons.append(Gtk.Button(label="Clear", action_name="win.clear-categories"))
        show = Gtk.Button(label="Show on Map", action_name="win.show-categories")
        show.add_css_class("suggested-action")
        buttons.append(show)
        view = Adw.ToolbarView(content=scrolled)
        view.add_top_bar(Adw.HeaderBar())
        view.add_bottom_bar(bar(buttons))
        self.set_child(view)
        self.connect("showing", lambda *_: self._mark())
        self.venue_changed()

    def venue_changed(self):
        """The places arrived or are new ones."""
        self._list.remove_all()
        self._checks = {}
        categories = self._venue().categories
        for category in categories:
            row = PlaceRow(category)
            check = Gtk.Image(
                icon_name="object-select-symbolic",
                accessible_role=Gtk.AccessibleRole.PRESENTATION,
                css_classes=["accent"],
            )
            row.add_suffix(check)
            self._checks[category.id] = (row, check)
            self._list.append(row)
        self._states.set_visible_child_name("list" if categories else "nothing")
        self._mark()

    def _mark(self):
        chosen = self._filters.chosen
        for category, (row, check) in self._checks.items():
            check.set_opacity(1 if category in chosen else 0)
            row.update_state([Gtk.AccessibleState.SELECTED], [int(category in chosen)])

    def _activated(self, _list, row):
        self._filters.toggle(row.place)
        self._mark()
