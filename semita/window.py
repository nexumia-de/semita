"""The main window: one server's venue, the map page and what happens on it."""

import logging
import time
from functools import partial

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402
from phosh_toolkit import closing, tasks  # noqa: E402

from semita import NAME, NIGHTLY  # noqa: E402
from semita.api.models import is_web_address  # noqa: E402
from semita.development import server_name  # noqa: E402
from semita.ui import texts  # noqa: E402
from semita.ui.agenda import Agenda  # noqa: E402
from semita.ui.categories_page import CategoriesPage  # noqa: E402
from semita.ui.filters import Filters  # noqa: E402
from semita.ui.map_page import MapPage  # noqa: E402
from semita.ui.map_setup import current_view, make_map, same_map  # noqa: E402
from semita.ui.offline import OfflineMap  # noqa: E402
from semita.ui.places import Places  # noqa: E402
from semita.ui.positioning import Positioning  # noqa: E402
from semita.ui.preferences import PreferencesDialog  # noqa: E402
from semita.ui.routes import Routes  # noqa: E402
from semita.ui.search_page import SearchPage  # noqa: E402
from semita.venue.loading import Loading  # noqa: E402
from semita.venue.state import StateFile  # noqa: E402

log = logging.getLogger(__name__)

# Seconds after which the map asks for changes when the user comes back.
STALE = 120


class Window(Adw.ApplicationWindow):
    """`client` is a semita.api.Client; open() changes it."""

    def __init__(self, app, client=None):
        super().__init__(application=app, title=NAME, default_width=360, default_height=720)
        self.set_size_request(360, 294)
        if NIGHTLY:
            # libadwaita's striped header bar for development builds.
            self.add_css_class("devel")
        self.client = self.venue = self.state = None
        self._loading = None
        self._loaded_at = 0
        self._waiting = []  # calls of when_ready()
        self.map_version = None  # the server's last_map_update
        self.map_page = MapPage()
        # One navigation view per window; every further page is pushed onto it.
        self.navigation = Adw.NavigationView()
        self.navigation.add(self.map_page)
        self.toasts = Adw.ToastOverlay(child=self.navigation)
        self.set_content(self.toasts)
        closing.Closer("semita").follow(self, self.navigation)
        self.places = Places(self)
        self.routes = Routes(self)
        self.filters = Filters(self)
        self.positioning = Positioning(self)
        self.offline = OfflineMap(self)
        self.agenda = Agenda(self)
        self._add_actions()
        self.connect("notify::is-active", self._active_changed)
        self.connect("notify::suspended", lambda *_: self.positioning.update_visible())
        self.navigation.connect(
            "notify::visible-page", lambda *_: self.positioning.update_visible()
        )
        self.connect("close-request", self._closing)
        self._network = Gio.NetworkMonitor.get_default()
        self._watch = self._network.connect("network-changed", self._network_changed)
        if client is not None:
            self.open(client)

    def _add_actions(self):
        places, routes = self.places, self.routes
        for name, call in {
            "search": lambda *_: self.search(),
            "locate": self.positioning.locate,
            "preferences": self._show_preferences,
            "retry": lambda *_: self.retry(),
            "place-details": places.show_details,
            "close-place": lambda *_: places.close(),
            "schedule": lambda *_: self.agenda.open_page(),
            "place-schedule": self.agenda.open_for_place,
            "categories": self.filters.open_page,
            "clear-categories": self.filters.clear,
            "show-categories": self.filters.show_on_map,
            "copy-place-link": places.copy_link,
            "route": routes.open_plan,
            "route-from-here": lambda *_: routes.use_place("origin"),
            "route-to-here": lambda *_: routes.use_place("destination"),
            "route-steps": routes.show_steps,
            "copy-route-link": routes.copy_link,
            "end-route": routes.end,
            "show-step": lambda *_: routes.go_to(routes.step),
            "previous-step": lambda *_: routes.go_to(routes.step - 1),
            "next-step": lambda *_: routes.go_to(routes.step + 1),
        }.items():
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", call)
            self.add_action(action)
        search_for = Gio.SimpleAction.new("search-for", GLib.VariantType("s"))
        search_for.connect("activate", lambda _action, text: self.search(text=text.get_string()))
        self.add_action(search_for)
        self._enable_map(False)
        for name in ("clear-categories", "show-categories"):
            self.enable(name, False)

    def _enable_map(self, enabled):
        for name in ("search", "search-for", "categories", "route", "locate"):
            self.enable(name, enabled)

    def enable(self, name, enabled):
        self.lookup_action(name).set_enabled(enabled)

    # The server

    def open(self, client):
        """Show the venue of `client`; nothing of an earlier one stays."""
        self._remember_view()
        if self._loading is not None:
            self._loading.cancelled = True
        self.navigation.pop_to_tag("map")
        self.places.close()
        self.routes.reset()
        self.filters.clear()
        self._waiting = []
        self.client = client
        self.venue = self.map_version = None
        self.state = StateFile(client.server)
        self._enable_map(False)
        self.map_page.title_widget.set_subtitle(server_name(client.server))
        self.map_page.banner.set_revealed(False)
        self.map_page.show_loading()
        self.positioning.open(client)
        self.offline.open(client)
        self.agenda.open(client)
        self._loading = Loading(client, self._venue_changed, self._loaded)
        self._loading.load()

    def _venue_changed(self, venue):
        old, self.venue = self.venue, venue
        if same_map(old, venue):
            self.map.set_labels(venue.labels())
        else:
            view = current_view(self.map) if self.map else self.state.view
            self.show_map(make_map(self.client, venue, view))
            self.places.follow_map(self.map)
            self.positioning.follow_map(self.map)
            if self.routes.itinerary:
                self.map.set_route(self.routes.itinerary.lines)
            self.update_markers()
        self.filters.refresh()
        self.agenda.venue_changed()
        self._enable_map(True)
        for page in self.navigation.get_navigation_stack():
            if isinstance(page, SearchPage | CategoriesPage):
                page.venue_changed()
        if venue.index is not None:
            waiting, self._waiting = self._waiting, []
            for call in waiting:
                call()

    def when_ready(self, call):
        """Run `call` now, or once the places of this server are known."""
        if self.venue is None or self.venue.index is None:
            self._waiting.append(call)
        else:
            call()

    def _loaded(self, error):
        self._loaded_at = time.monotonic()
        if self.venue is None:
            title = "No Map" if error is None else "Map Not Available"
            text = "This server has no map" if error is None else texts.problem(error)
            self.map_page.show_error(title, text)
            return
        self._tell_connection(error)
        self.agenda.load()
        tasks.run(self.client.updates, partial(self._updated, self.client))

    def _updated(self, client, updates, error):
        """New tiles when the map changed since the last look."""
        if client is not self.client or error is not None or self.map is None:
            return
        if self.map_version not in (None, updates.map):
            self.map.reload()
        self.map_version = updates.map

    def _tell_connection(self, error):
        banner = self.map_page.banner
        if self.client.online is False:
            banner.set_title("Offline, showing saved data")
        elif error is not None:
            banner.set_title("Some places are missing")
        banner.set_revealed(self.client.online is False or error is not None)

    def retry(self):
        """The user or a new network asks again."""
        if self.client is None:
            return
        self.client.retry_now()
        if self.map is None:
            self.map_page.show_loading()
        else:
            self.map.retry_now()
        self._loading.load()

    def _network_changed(self, _monitor, available):
        if available and self.client is not None and self.client.online is False:
            self.retry()

    def _active_changed(self, *_):
        if self.client is None:
            return
        if not self.is_active():
            self._remember_view()
        elif self.map and time.monotonic() - self._loaded_at > STALE:
            self._loading.load()

    def _remember_view(self):
        """An earlier one stays if this one says where the user is."""
        if not self.map or self.positioning.own_place.shown_in(self.map.view):
            return
        if view := current_view(self.map):
            self.state.view = view
            self.state.save()

    def _closing(self, *_):
        self._remember_view()
        self.positioning.close()
        self.offline.close()
        self._network.disconnect(self._watch)
        return False

    # The map

    @property
    def map(self):
        """The MapView, or None before there is one."""
        return self.map_page.map

    def show_map(self, map_view):
        self.map_page.show_map(map_view)

    def update_bar(self):
        """The bar below the map: the place, else the route, else search."""
        shown = "place" if self.places.place else "route" if self.routes.itinerary else "search"
        self.map_page.show_bar(shown)
        self.agenda.update_card()

    def update_markers(self):
        self.map.set_markers([*self.routes.markers, *self.places.markers])

    # For pages and actions

    def search(self, title="Search", chosen=None, text="", position=None):
        """`chosen(place)` instead of showing the place on the map."""
        if chosen is None:
            self.navigation.pop_to_tag("map")
        page = SearchPage(
            title,
            lambda: self.venue,
            lambda: self.state.recent,
            chosen or self._chosen,
            text,
            position,
        )
        self.navigation.push(page)

    def _chosen(self, place):
        self.navigation.pop_to_tag("map")
        self.places.choose(place)

    def _show_preferences(self, *_):
        if self.client is not None and self.get_visible_dialog() is None:
            PreferencesDialog(self).present(self)

    def toast(self, title, button=None, pressed=None):
        """Returns the toast, to dismiss it when it no longer applies."""
        toast = Adw.Toast(title=title, use_markup=False)
        if button:
            toast.set_button_label(button)
            toast.connect("button-clicked", lambda *_: pressed())
        self.add_toast(toast)
        return toast

    def add_toast(self, toast):
        """On the map page above the bar, which stays usable."""
        on_map = self.navigation.get_visible_page() is self.map_page
        (self.map_page if on_map else self.toasts).add_toast(toast)

    def copy(self, link):
        self.get_clipboard().set_content(Gdk.ContentProvider.new_for_value(link))
        self.toast("Link copied")

    def open_link(self, url):
        """In the browser. Checked again here, where it leaves the app."""
        if not is_web_address(url):
            self.toast("The link cannot be opened")
            return

        def opened(launcher, result):
            try:
                launcher.launch_finish(result)
            except GLib.Error as error:
                log.debug("link not opened: %s", error.message)
                if not error.matches(Gtk.dialog_error_quark(), Gtk.DialogError.DISMISSED):
                    self.toast("The link cannot be opened")

        Gtk.UriLauncher.new(url).launch(self, None, opened)
