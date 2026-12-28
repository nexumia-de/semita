"""The invented venue of the demo and the actions that open its states, as
the release screenshots do."""

import re
import tomllib

import gi
import pytest

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gdk, Gio, GLib  # noqa: E402

from semita import development  # noqa: E402
from semita.api import Client  # noqa: E402
from semita.ui.search_page import SearchPage  # noqa: E402
from semita.ui.steps_page import StepsPage  # noqa: E402
from semita.venue.state import StateFile  # noqa: E402
from semita.window import Window  # noqa: E402
from tests import demo_server  # noqa: E402
from tests import demo_venue as demo  # noqa: E402
from tests.conftest import ROOT  # noqa: E402
from tests.floor_plan import OUTSIDE, tile_png  # noqa: E402
from tests.test_ui import until  # noqa: E402

RELEASE = tomllib.loads((ROOT / "release.toml").read_text(encoding="utf-8"))


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    server = demo_server.serve()
    window = Window(app, Client(server.url, "en"))
    window.present()
    until(lambda: app.props.active_window is window)
    yield window
    window._loading.cancelled = True
    window.destroy()
    server.stop()


def test_rooms_lie_in_their_building():
    for room in demo.ROOMS:
        left, bottom, right, top = room.box
        assert any(
            x1 <= left < right <= x2 and y1 <= bottom < top <= y2
            for x1, y1, x2, y2 in demo.BUILDINGS[room.level]
        ), room.title


def test_groups_and_ids_fit():
    ids = [room.id for room in demo.ROOMS]
    assert len(set(ids)) == len(ids)
    assert all(member in ids for *_, members in demo.GROUPS for member in members)


def test_tiles_show_the_plan():
    def pixel(tile, column, row):
        texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(tile_png(*tile)))
        assert (texture.get_width(), texture.get_height()) == (257, 257)
        at = row * 257 * 4 + column * 4
        blue, green, red, _alpha = (
            Gdk.TextureDownloader.new(texture).download_bytes()[0].get_data()[at : at + 4]
        )
        return f"#{red:02x}{green:02x}{blue:02x}"

    # Zoom 0: x 0…256, y 0…256. The upper left corner is outside.
    assert pixel((demo.GROUND, 0, 0, -1), 0, 0) == OUTSIDE
    assert pixel((demo.GROUND, 0, 0, -1), 75, 256 - 85) != OUTSIDE


def test_actions_wait_for_the_places(app, window):
    """Activated at once, as over D-Bus right after the start."""
    app.activate_action("show-place", GLib.Variant("s", "cafe"))
    until(lambda: window.places.place)
    assert window.places.place.title == "Café"


def test_route_and_its_steps(app, window):
    app.activate_action("show-route", GLib.Variant("(ss)", ("info-desk", "30")))
    app.activate_action("show-route-steps")
    until(lambda: isinstance(window.navigation.get_visible_page(), StepsPage))
    assert len(window.routes.itinerary.steps) == 5


def test_search_and_an_unknown_place(app, window):
    app.activate_action("search", GLib.Variant("s", "room"))
    until(lambda: isinstance(window.navigation.get_visible_page(), SearchPage))
    app.activate_action("show-place", GLib.Variant("s", "nowhere"))
    assert window.places.place is None


def test_release_screenshots_use_actions_of_the_app(app):
    for shot in RELEASE["screenshots"]["shot"]:
        for text in shot.get("actions", ()):
            name, value = re.fullmatch(r"app\.([a-z-]+)(?:\((.+)\))?", text).groups()
            action = app.lookup_action(name)
            assert isinstance(action, Gio.Action), text
            kind = action.get_parameter_type()
            assert (value is None) == (kind is None), text
            if value:
                GLib.Variant.parse(kind, value, None, None)


def test_the_demo_stores_no_consent(app, window, monkeypatch):
    """Not for the invented venue and not for a server chosen after it."""
    monkeypatch.setenv("SEMITA_DEMO", str(ROOT / "tests"))
    monkeypatch.setenv("SEMITA_POSITION", "still")
    demo_url = development.server_address("")
    other = window.client
    window.open(Client(demo_url, "en"))
    positioning = window.positioning
    assert positioning.allowed
    until(lambda: positioning.locator.fix)
    positioning.allowed = False
    positioning.allowed = True
    window.state.save()
    window.open(other)
    assert not positioning.allowed
    assert positioning.locator.fix is None
    window.state.save()
    for server in (demo_url, other.server):
        assert StateFile(server).locating is False
