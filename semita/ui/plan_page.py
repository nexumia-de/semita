"""Where a route starts and ends, and the way to its options."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402
from phosh_toolkit import widgets as toolkit  # noqa: E402

from semita.ui.widgets import bar, icon_button  # noqa: E402


class PlanPage(Adw.NavigationPage):
    """Shows what `routes` (routes.py) holds; `pick(end)` lets the user
    choose "origin" or "destination", `edit_options()` the options."""

    def __init__(self, routes, pick, edit_options):
        super().__init__(title="Route")
        self._routes = routes
        self._banner = Adw.Banner()
        self._banner.connect("button-clicked", lambda *_: routes.find())
        ends = Adw.PreferencesGroup()
        self._ends = {}
        for end, title in (("origin", "From"), ("destination", "To")):
            row = Adw.ActionRow(title=title, use_markup=False, activatable=True)
            row.add_css_class("property")
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _row, end: pick(end), end)
            ends.add(row)
            self._ends[end] = row
        more = Adw.PreferencesGroup()
        self._options = Adw.ActionRow(title="Route Options", use_markup=False, activatable=True)
        self._options.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self._options.connect("activated", lambda *_: edit_options())
        more.add(self._options)
        page = Adw.PreferencesPage()
        page.add(ends)
        page.add(more)
        self._find = Gtk.Button(hexpand=True, css_classes=["suggested-action"])
        self._find.connect("clicked", lambda *_: routes.find())
        swap = icon_button("semita-swap-symbolic", "Swap Start and Destination")
        swap.connect("clicked", lambda *_: routes.swap())
        buttons = Gtk.Box(spacing=6)
        buttons.append(swap)
        buttons.append(self._find)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        view.add_top_bar(self._banner)
        view.add_bottom_bar(bar(buttons))
        self.set_child(view)
        self.update()

    def update(self):
        routes = self._routes
        for end, row in self._ends.items():
            place = getattr(routes, end)
            row.set_subtitle(place.title if place else "Choose a place")
        self._options.set_sensitive(bool(routes.form))
        self._options.set_subtitle(
            routes.options_text if routes.form else "Available after the first route"
        )
        # The old text stays while the banner slides away.
        if routes.problem:
            self._banner.set_title(routes.problem)
            self._banner.set_button_label("Try Again" if routes.can_retry else None)
        self._banner.set_revealed(bool(routes.problem))
        self._find.set_sensitive(routes.complete and not routes.busy)
        if routes.busy:
            content = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
            spinner = toolkit.spinner()
            spinner.set_size_request(16, 16)
            content.append(spinner)
            content.append(Gtk.Label(label="Finding Route…"))
            self._find.set_child(content)
        else:
            self._find.set_label("Show Route")
