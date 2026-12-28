"""The app used like a person would, with the recorded server."""

import time
from types import SimpleNamespace

import gi
import pytest

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from semita.api import Client  # noqa: E402
from semita.ui.details_page import DetailsPage  # noqa: E402
from semita.ui.options_page import OptionsPage  # noqa: E402
from semita.ui.plan_page import PlanPage  # noqa: E402
from semita.ui.search_page import SearchPage  # noqa: E402
from semita.ui.steps_page import StepsPage  # noqa: E402
from semita.ui.widgets import PlaceRow  # noqa: E402
from semita.window import Window  # noqa: E402
from tests import recorded_server  # noqa: E402


def until(condition):
    end = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < end, "nothing happened"
        GLib.MainContext.default().iteration(False)
        time.sleep(0.002)


def inside(widget, kind):
    """All widgets of a class in `widget`."""
    found, waiting = [], [widget]
    while waiting:
        widget = waiting.pop()
        if isinstance(widget, kind):
            found.append(widget)
        child = widget.get_first_child()
        while child:
            waiting.append(child)
            child = child.get_next_sibling()
    return found


class User:
    def __init__(self, app, server):
        self.server = server
        self.window = Window(app, Client(server.url, "en"))
        self.window.present()

    def do(self, action, value=None):
        found = self.window.lookup_action(action)
        assert found.get_enabled(), action
        found.activate(None if value is None else GLib.Variant("s", value))

    @property
    def page(self):
        return self.window.navigation.get_visible_page()

    def on(self, kind):
        until(lambda: isinstance(self.page, kind))
        return self.page

    @property
    def bar(self):
        return self.window.map_page.shown_bar

    def ready(self):
        until(lambda: self.window.venue and self.window.venue.index)
        until(lambda: self.window.map.view.width)
        until(lambda: not self.window._loading.running)

    def find(self, text):
        """Type a search and press Enter."""
        page = self.on(SearchPage)
        page._entry.set_text(text)
        page._entry.emit("activate")

    def choose(self, text):
        self.do("search")
        self.find(text)
        until(lambda: self.window.places.place)

    def route(self, start="hall a1", end="marseille wc left"):
        self.choose(end)
        self.do("route-to-here")
        self.find(start)


@pytest.fixture
def server():
    server = recorded_server.serve()
    yield server
    server.stop()


@pytest.fixture
def user(app, server, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    Adw.StyleManager.get_default()
    user = User(app, server)
    yield user
    user.window._loading.cancelled = True
    user.window.destroy()


def test_the_map_with_names_and_no_field_in_focus(user):
    user.ready()
    assert user.window.map.level == 2
    assert user.window.map._labels._labels[2]
    assert user.bar == "search"
    assert not isinstance(user.window.get_focus(), Gtk.Editable)
    until(lambda: any("/map/" in line for line in user.server.lines()))


def test_search_lists_recent_places_and_categories(user):
    user.ready()
    user.choose("welcome center central")
    user.do("search")
    page = user.on(SearchPage)
    rows = [row.place.title for row in inside(page._ideas, PlaceRow)]
    assert "Welcome Center Central Downstairs" in rows
    assert "WC" in rows
    page._entry.set_text("no such place")
    until(lambda: page._states.get_visible_child_name() == "nothing")


def test_a_chosen_place_is_shown_with_outline_and_details(user):
    user.ready()
    user.choose("welcome center central")
    assert user.bar == "place"
    until(lambda: user.window.map._overlays.outline)
    assert [marker.x for marker in user.window.map._overlays.markers] == [240.71]
    user.do("place-details")
    page = user.on(DetailsPage)
    until(lambda: page._parts)
    space = next(r for r in inside(page, PlaceRow) if r.place.id == 130)
    space.emit("activated")
    until(lambda: user.window.places.place.id == 130)
    assert user.page is user.window.map_page
    user.do("close-place")
    assert user.bar == "search"
    assert not user.window.map._overlays.markers


def test_details_without_an_answer_can_be_asked_for_again(user):
    user.ready()
    user.choose("hall a1")
    user.do("place-details")  # not recorded: 404
    page = user.on(DetailsPage)
    until(page._banner.get_revealed)


def test_a_tap_and_a_long_press(user):
    user.ready()
    view = user.window.map
    view.emit("tapped", 658.0, 300.0, 2)
    assert user.window.places.place.id == 951
    view.emit("long-pressed", 658.0, 300.0, 2)
    until(lambda: user.window.places.place.type == "customlocation")
    assert user.window.places.place.id == "c:0:658.00:300.00"
    # Hall A1 is too large to be what a tap means.
    view.emit("tapped", 290.0, 210.0, 2)
    until(lambda: user.window.places.place.id == "c:0:290.00:210.00")


def test_a_late_answer_to_a_tap_does_not_replace_a_newer_choice(user):
    user.ready()
    user.window.map.emit("tapped", 290.0, 210.0, 2)
    user.window.places.choose(user.window.venue.by_id[476])
    before = len(user.server.lines())
    until(lambda: len(user.server.lines()) > before)
    end = time.monotonic() + 0.3
    while time.monotonic() < end:
        GLib.MainContext.default().iteration(False)
    assert user.window.places.place.id == 476


def test_a_route_is_drawn_and_walked(user):
    user.ready()
    user.route()
    until(lambda: user.bar == "route")
    routes, view = user.window.routes, user.window.map
    assert user.page is user.window.map_page
    assert view._overlays.route == routes.itinerary.lines
    assert not user.window.lookup_action("previous-step").get_enabled()
    for _ in range(3):
        user.do("next-step")
    assert view.level == 214
    user.do("route-steps")
    user.on(StepsPage)
    routes._step_chosen(len(routes.itinerary.steps) - 1)
    until(lambda: user.page is user.window.map_page)
    assert view.level == 215
    assert not user.window.lookup_action("next-step").get_enabled()


def test_a_place_during_a_route_and_ending_it(user):
    user.ready()
    user.route()
    until(lambda: user.bar == "route")
    routes = user.window.routes
    user.window.map.emit("tapped", 658.0, 300.0, 2)
    assert user.bar == "place"
    user.do("close-place")
    assert user.bar == "route"
    undone = []
    user.window.toast = lambda _title, _button, undo: undone.append(undo) or Adw.Toast()
    user.do("next-step")
    user.do("end-route")
    assert (user.bar, routes.origin, user.window.map._overlays.route) == ("search", None, ())
    undone[0]()
    assert (user.bar, routes.step, routes.origin.id) == ("route", 1, 3)


def test_no_route_and_other_ends(user):
    user.ready()
    user.route(start="level 3")
    page = user.on(PlanPage)
    until(page._banner.get_revealed)
    assert page._banner.get_title() == "Unreachable location"
    assert not page._banner.get_button_label()
    user.window.routes.swap()
    assert user.window.routes.origin.id == 476
    assert not page._banner.get_revealed()
    user.window.navigation.pop()
    # The next route starts anew.
    until(lambda: user.window.routes.origin is None)


def test_a_route_within_one_place_makes_no_sense(user):
    user.ready()
    routes, places = user.window.routes, user.window.venue.by_id
    routes.set_end("origin", places[274])
    routes.set_end("destination", places[274])
    assert routes.origin is None
    routes.set_end("origin", places[784])  # its group
    routes.set_end("destination", places[274])
    assert routes.origin is None


def test_options_are_offered_kept_and_sent(user):
    user.ready()
    user.route()
    until(lambda: user.bar == "route")
    user.do("route")
    page = user.on(PlanPage)
    page._options.emit("activated")
    options = user.on(OptionsPage)
    row = next(row for row, field in options._rows if field.name == "waytype_1")
    assert row.get_title() == "Stairs"
    row.set_selected(3)
    assert user.window.state.options.way_types["1"] == "avoid"
    user.window.navigation.pop()
    user.on(PlanPage)
    user.window.routes.find()
    until(lambda: user.bar == "route" and user.page is user.window.map_page)
    body = user.server.requests[-1][2]
    assert b'"1": "avoid"' in body


def test_refused_options_are_dropped(user):
    user.ready()
    user.window.state.options = user.window.client.route_options().with_choice("mode", "old")
    plain = user.server.answers["POST /api/v2/routing/route/"]

    def refuse(request):
        return (422, {}, {}) if b"options_override" in request[2] else plain(request)

    user.server.answers["POST /api/v2/routing/route/"] = refuse
    user.route()
    page = user.on(PlanPage)
    until(page._banner.get_revealed)
    assert user.window.state.options is None
    user.window.routes.find()
    until(lambda: user.bar == "route")


def test_offline_the_map_and_search_go_on(user, app):
    user.ready()
    user.window.map.centre_on(400, 300, 214, 2)
    until(lambda: user.window.map.motion._animation is None)
    user.window.close()
    user.server.stop()
    again = User(app, user.server)
    again.ready()
    window = again.window
    until(window.map_page.banner.get_revealed)
    assert (window.map.level, round(window.map.view.x)) == (214, 400)
    window.map.emit("tapped", 240.0, 340.0, 2)
    until(lambda: window.places.place)
    assert window.places.place.id == 274
    again.route()
    page = again.on(PlanPage)
    until(page._banner.get_revealed)
    assert page._banner.get_button_label() == "Try Again"
    window.destroy()


def test_no_server_and_nothing_stored(user, server, app, tmp_path, monkeypatch):
    user.ready()
    server.stop()
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "empty"))
    again = User(app, server)
    window = again.window
    until(lambda: inside(window.map_page, Adw.StatusPage) and not window._loading.running)
    page = inside(window.map_page, Adw.StatusPage)[0]
    assert page.get_title() == "Map Not Available"
    assert not window.lookup_action("search").get_enabled()
    window.destroy()


def test_another_server_starts_anew(user):
    user.ready()
    user.route()
    until(lambda: user.bar == "route")
    other = recorded_server.serve()
    user.window.open(Client(other.url, "en"))
    assert user.window.map is None
    user.ready()
    assert (user.bar, user.window.places.place) == ("search", None)
    assert not user.window.map._overlays.route
    other.stop()


def test_nothing_of_the_old_server_comes_back(user):
    user.ready()
    user.route()
    until(lambda: user.bar == "route")
    window, routes, undone = user.window, user.window.routes, []
    user.do("route")
    user.on(PlanPage)
    routes.edit_options()
    user.on(OptionsPage)
    assert routes.choices._defaults
    window.navigation.pop_to_tag("map")
    window.toast = lambda _title, _button, undo: undone.append(undo) or Adw.Toast()
    user.do("end-route")
    old, other = window.client, recorded_server.serve()
    window.open(Client(other.url, "en"))
    assert (routes.choices._defaults, routes.origin, routes._undo) == (None, None, None)
    undone[0]()
    window._updated(old, SimpleNamespace(map="old"), None)
    user.ready()
    undone[0]()
    assert (routes.itinerary, window.map._overlays.route) == (None, ())
    assert window.map_version != "old"
    other.stop()


def test_other_links_do_not_leave_the_app(user, monkeypatch):
    opened, toasts = [], []
    launcher = SimpleNamespace(launch=lambda *_: None)
    monkeypatch.setattr(Gtk.UriLauncher, "new", lambda url: opened.append(url) or launcher)
    user.window.toast = toasts.append
    for url in ("file:///etc/passwd", "tel:110", "https://example.org/"):
        user.window.open_link(url)
    assert opened == ["https://example.org/"]
    assert len(toasts) == 2


def test_a_place_tapped_at_the_lower_edge_is_not_hidden(user):
    user.ready()
    view = user.window.map
    view.centre_on(658.6, 300.13, 2, 3)
    until(lambda: view.motion._animation is None)
    view.set_view(view.view.panned(0, view.view.height / 2 - 4))
    height = view.view.height
    view.emit("tapped", 658.6, 300.13, 2)
    until(lambda: view.view.height < height)
    until(lambda: view.view.to_widget(658.6, 300.13)[1] <= view.view.height - 23)


def test_a_changed_map_loads_new_tiles(user):
    user.ready()
    until(lambda: user.window.map_version)
    user.window.map_version = "older"
    generation = user.window.map._loader._generation
    user.window.retry()
    until(lambda: user.window.map._loader._generation == generation + 1)


def test_closed_pages_are_freed(user):
    user.ready()
    user.route()
    until(lambda: user.bar == "route")
    user.window.places.choose(user.window.venue.by_id[274])
    for action in ("search", "place-details", "route-steps", "route"):
        user.do(action)
        until(lambda: user.page is not user.window.map_page)
        gone = user.page.weak_ref()
        user.window.navigation.pop()

        def freed(gone=gone):
            import gc

            gc.collect()
            return gone() is None

        until(freed)
