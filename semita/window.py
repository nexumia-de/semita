"""The main window. A placeholder page until the app has a server to show."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, Gtk  # noqa: E402

from semita import NAME, NIGHTLY  # noqa: E402
from semita.map import FloorSwitcher  # noqa: E402


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=NAME, default_width=360, default_height=720)
        self.set_size_request(360, 294)
        if NIGHTLY:
            # libadwaita's striped header bar for development builds.
            self.add_css_class("devel")
        header = Adw.HeaderBar()
        header.pack_end(self._menu_button())
        self._page = Adw.ToolbarView()
        self._page.add_top_bar(header)
        self._page.set_content(
            Adw.StatusPage(
                icon_name="mark-location-symbolic",
                title="No Map Yet",
                description="This version does not show a map yet",
            )
        )
        # One navigation view per window; every further page is pushed onto it.
        self.navigation = Adw.NavigationView()
        self.navigation.add(Adw.NavigationPage(title=NAME, tag="map", child=self._page))
        self.toasts = Adw.ToastOverlay(child=self.navigation)
        self.set_content(self.toasts)

    def show_map(self, map_view):
        """The map with its level buttons instead of the placeholder."""
        overlay = Gtk.Overlay(child=map_view)
        overlay.add_overlay(FloorSwitcher(map_view))
        self._page.set_content(overlay)

    def _menu_button(self):
        menu = Gio.Menu()
        menu.append("What's New", "app.whats-new")
        menu.append("Report a Problem…", "app.report-problem")
        menu.append(f"About {NAME}", "app.about")
        button = Gtk.MenuButton(
            icon_name="open-menu-symbolic", menu_model=menu, primary=True, tooltip_text="Main Menu"
        )
        button.update_property([Gtk.AccessibleProperty.LABEL], ["Main Menu"])
        return button
