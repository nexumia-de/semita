"""The client against a local server with the recorded answers."""

import json
from pathlib import Path

import pytest
from phosh_toolkit.testing import run_until

from semita.api import Client, NotFound, Refused, ServerError, follow
from semita.api.access import TileAccess
from semita.api.client import system_language
from semita.api.fetch import Reply
from semita.api.models import Bounds, Point
from semita.api.position import WifiPeer
from semita.api.route import NoRoute, RouteOptions

COOKIE = "c3nav_tile_access=1:abc=:x; Domain={}; HttpOnly; Max-Age=60; Path=/"
PEER = WifiPeer("02:00:00:00:00:01", "40C3", -60, 5180, 4.5)


def test_reads_the_map_and_keeps_it(client, server, recorded):
    server.api("map/settings/", recorded("settings"))
    server.api("map/bounds/", recorded("bounds"))
    server.api("mapdata/levels/", recorded("levels"))
    server.api("map/locations/", recorded("locations"))
    server.api("map/locations/?searchable=true", recorded("locations_searchable"))
    server.api("map/locations/274/display/", recorded("location_display_274"))
    server.api("map/locations/274/geometry/", recorded("location_geometry_274"))
    server.api("routing/options/", recorded("route_options"))

    def everything(**stored):
        return [
            client.settings(**stored),
            client.bounds(**stored),
            client.levels(**stored),
            client.locations(**stored),
            client.locations(searchable=True, **stored),
            client.details(274, **stored),
            client.geometry(274, **stored),
            client.route_options(**stored),
        ]

    assert everything(stored=True) == [None] * 8
    fresh = everything()
    assert fresh[1] == Bounds(-164.05, -44.02, 836.95, 555.98)
    assert client.tile_base(fresh[0]) == "https://tiles.40c3.c3nav.de/"
    for _line, headers, _body in server.requests:
        assert headers["x-api-key"] == "anonymous"
        assert headers["accept-language"] == "en"
    server.stop()
    assert everything(stored=True) == fresh
    assert everything() == fresh
    assert client.online is False


def test_one_location(client, server, recorded):
    hall = next(item for item in recorded("locations") if item["id"] == 3)
    server.api("map/locations/3/", hall)
    server.api("map/locations/by-slug/ha1/", hall)
    assert client.location(3) == client.location("3") == client.location("ha1")
    with pytest.raises(NotFound):
        client.location("p:951")
    assert server.lines()[-1] == "GET /api/v2/map/locations/by-slug/p:951/"


def test_points_on_the_map_are_not_stored(client, server, recorded):
    server.api("map/locations/c:0:262.84:230.82/", recorded("location_custom"))
    assert client.location("c:0:262.84:230.82").title == "Near Attraktor"
    assert client.location("c:0:262.84:230.82", stored=True) is None


def test_a_moving_place(client, server, recorded):
    server.api("map/positions/7/", {"available": False, "id": 7, "title": "Trolley"}, etag="")
    assert client.moving_place(7) is None
    server.api("map/positions/7/", {**recorded("location_custom"), "available": True}, etag="")
    assert client.moving_place(7).level == 2


def test_route(client, server, recorded):
    server.api("routing/route/", recorded("route_3_274"), method="POST")
    route = client.route(3, "c:0:262.84:230.82")
    _line, headers, body = server.requests[-1]
    assert headers["content-type"] == "application/json"
    assert json.loads(body) == {"origin": 3, "destination": "c:0:262.84:230.82"}
    client.route(route.origin, "274", RouteOptions(way_types={"1": "avoid"}))
    sent = json.loads(server.requests[-1][2])
    assert (sent["origin"], sent["destination"]) == (3, 274)
    assert sent["options_override"] == {
        "mode": "fastest",
        "walk_speed": "default",
        "restrictions": "normal",
        "way_types": {"1": "avoid"},
    }
    server.api("routing/route/", recorded("route_unreachable"), method="POST")
    assert client.route(3, 274) == NoRoute("Unreachable location.")
    server.api("routing/route/", recorded("error_route_422"), 422, method="POST")
    with pytest.raises(NotFound):
        client.route(1, 2)
    with pytest.raises(ValueError):
        client.route("p:951", 2)


def test_refused_route_options_are_no_unknown_place(client, server, recorded):
    def answer(request):
        if "options_override" in json.loads(request[2]):
            return 422, {"detail": "unknown way type"}, {}
        return 200, recorded("route_3_274"), {}

    server.answers["POST /api/v2/routing/route/"] = answer
    with pytest.raises(Refused):
        client.route(3, 274, RouteOptions(way_types={"99": "avoid"}))
    server.api("routing/route/", recorded("error_route_422"), 422, method="POST")
    with pytest.raises(NotFound):
        client.route(1, 274, RouteOptions())


def test_an_unexpected_answer_is_a_server_error(client, server):
    server.api("routing/route/", {"nothing": "known"}, method="POST")
    with pytest.raises(ServerError):
        client.route(1, 2)


def test_position_with_a_session_key(client, server, recorded):
    keys = iter(("session:one", "session:two"))
    server.answers["GET /api/v2/auth/session/"] = lambda _request: (200, {"key": next(keys)}, {})
    found = recorded("locate_position")
    accepted = ["session:one"]

    def locate(request):
        if request[1]["x-api-key"] not in accepted:
            return 401, {"detail": "Invalid API key."}, {}
        return 200, {**found, "precision": 4.5}, {}

    server.answers["POST /api/v2/positioning/locate/"] = locate
    position = client.locate([PEER])
    assert (position.location.level, position.precision) == (2, 4.5)
    # The answer has no "point" and no type: both are worked out.
    assert position.location.point == Point(2, 262.84, 230.82)
    assert position.location.type == "customlocation"
    assert "x-api-key" not in server.requests[0][1]
    assert json.loads(server.requests[-1][2]) == {
        "wifi_peers": [
            {
                "bssid": "02:00:00:00:00:01",
                "ssid": "40C3",
                "rssi": -60,
                "frequency": 5180,
                "moved_since": 4.5,
            }
        ],
        "ibeacon_peers": [],
    }
    client.locate([])
    assert server.lines().count("GET /api/v2/auth/session/") == 1
    accepted[:] = ["session:two"]
    client.locate([])
    assert server.lines().count("GET /api/v2/auth/session/") == 2
    accepted.clear()
    keys = iter(("session:three",))
    with pytest.raises(Refused):
        client.locate([])


def test_nothing_personal_is_shown_or_stored(client, server, recorded, tmp_path, caplog):
    caplog.set_level("DEBUG")
    server.api("auth/session/", {"key": "session:secret"})
    server.api("positioning/locate/", recorded("locate_position"), method="POST")
    position = client.locate([PEER])
    assert repr(PEER) == "WifiPeer()"
    assert repr(position) == "Position()"
    assert not [path for path in Path(tmp_path).rglob("*") if path.is_file()]
    assert "secret" not in caplog.text


def test_position_unknown(client, server, recorded):
    server.api("auth/session/", {"key": "session:one"})
    server.api("positioning/locate/", recorded("locate_no_position"), method="POST")
    assert client.locate([]) is None


def test_network_names_from_the_web_page(client, server):
    def page(main):
        body = f"<!doctype html><html><body>{main}</body></html>".encode()
        server.answers["GET /"] = (200, body, {"Content-Type": "text/html; charset=utf-8"})

    assert client.wifi_names(stored=True) is None
    page('<main class="map" data-ssids="[&quot;40C3&quot;,&quot;40C3-open&quot;]" data-state="{}">')
    assert client.wifi_names() == ("40C3", "40C3-open")
    page('<main class="map" data-state="{}">')
    assert client.wifi_names() == ()
    for main in ("<main>Log in</main>", '<main data-state="{}" data-ssids="x">'):
        page(main)
        with pytest.raises(ServerError):
            client.wifi_names()
    # Another page does not replace the last answer.
    assert client.wifi_names(stored=True) == ()


def test_tiles_come_with_the_cookie(client, server, recorded):
    server.api("updates/fetch/", recorded("updates_fetch"), etag="")
    server.answers["GET /api/v2/updates/fetch/"][2]["Set-Cookie"] = COOKIE.format("127.0.0.1")
    for name in ("1", "2"):
        server.answers[f"GET /map/2/0/{name}/-2/0.png"] = (200, b"png" + name.encode(), {})
    base = client.tile_base(client_settings(None))
    assert base == f"{server.url}/map/"
    first, second = f"{base}2/0/1/-2/0.png", f"{base}2/0/2/-2/0.png"
    assert client.tile(first, stored=True) is None
    assert client.tile(first) == b"png1"
    assert client.tile(second) == b"png2"
    assert client.tile(first) == b"png1"
    assert [line.split("/")[-1] for line in server.lines()] == ["", "0.png", "0.png"]
    assert server.requests[1][1]["cookie"] == "c3nav_tile_access=1:abc=:x"
    assert "x-api-key" not in server.requests[1][1]
    server.stop()
    assert client.tile(second, stored=True) == b"png2"


def client_settings(tile_server):
    from semita.api.models import Settings

    return Settings(None, None, tile_server)


def test_the_cookie_ends_and_stays_with_its_domain():
    now = [0.0]
    renewed = []

    def renew():
        renewed.append(now[0])
        access.store(COOKIE.format(".40c3.example"))

    access = TileAccess("https://40c3.example", renew, lambda: now[0])
    tiles = "https://tiles.40c3.example/2/0/1/-2/0.png"
    assert access.headers(tiles) == {"Cookie": "c3nav_tile_access=1:abc=:x"}
    assert access.headers("https://not40c3.example/") == {}
    assert access.headers("http://tiles.40c3.example/") == {}
    now[0] = 54
    access.headers(tiles)
    assert renewed == [0]
    now[0] = 56
    access.headers(tiles)
    assert renewed == [0, 56]
    access.store("c3nav_tile_access=evil; Domain=other.example")
    access.store("c3nav_session=other")
    assert access.headers(tiles) == {"Cookie": "c3nav_tile_access=1:abc=:x"}


@pytest.mark.parametrize("deleted", ['""; Max-Age=0', "; Max-Age=60", "1:abc; Max-Age=0"])
def test_a_deleted_cookie_is_none_and_not_asked_for_again_at_once(deleted):
    now = [0.0]
    renewed = []

    def renew():
        renewed.append(now[0])
        access.store(f"c3nav_tile_access={deleted}; Path=/")

    access = TileAccess("https://40c3.example", renew, lambda: now[0])
    for second in range(60):
        now[0] = second
        assert access.headers("https://40c3.example/map/a.png") == {}
    assert renewed == [0, 30]


def test_tiles_load_without_a_cookie(client, server):
    server.answers["GET /map/a.png"] = (200, b"png", {})
    server.answers["GET /map/b.png"] = (200, b"png", {})
    assert client.tile(f"{server.url}/map/a.png") == b"png"
    assert client.tile(f"{server.url}/map/b.png") == b"png"
    assert server.lines().count("GET /api/v2/updates/fetch/") == 1


def test_follow_shows_the_copy_then_the_answer(client, server, recorded):
    calls = []

    def shown(*args):
        calls.append(args)

    def last():
        return calls and calls[-1][2]

    follow(client.levels, shown)
    run_until(last)
    assert [(type(error), final) for _value, error, final in calls] == [(NotFound, True)]

    server.api("mapdata/levels/", recorded("levels"))
    calls.clear()
    follow(client.levels, shown)
    run_until(last)
    ((levels, error, final),) = calls
    assert levels and error is None and final

    calls.clear()
    follow(client.levels, shown)
    run_until(last)
    (copy, _, first_final), (same, _, _) = calls
    assert not first_final
    assert same is copy

    server.api("mapdata/levels/", recorded("levels")[:1], etag='"new"')
    calls.clear()
    follow(client.levels, shown)
    run_until(last)
    assert [len(value) for value, _, _ in calls] == [len(levels), 1]


def test_language(monkeypatch):
    from gi.repository import GLib

    for names, expected in ((["de_DE.UTF-8", "de"], "de"), (["C"], "en"), (["C.UTF-8"], "en")):
        monkeypatch.setattr(GLib, "get_language_names", lambda names=names: names)
        assert system_language() == expected


def test_default_server():
    assert Client(language="de").server == "https://40c3.c3nav.de"


def test_a_tile_for_the_map_tells_whether_it_is_confirmed(client, server):
    url = f"{server.url}/map/a.png"
    server.answers["GET /map/a.png"] = (200, b"old", {})
    assert client.tile_reply(url) == Reply(b"old", True)
    server.answers["GET /map/a.png"] = (200, b"new", {})
    assert client.tile_reply(url) == Reply(b"old", True)
    # After a change of the map the copy of the last minutes is too old.
    assert client.tile_reply(url, renew=True) == Reply(b"new", True)
    server.stop()
    assert client.tile_reply(url, renew=True) == Reply(b"new", False)
