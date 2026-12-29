"""What the map shows of the recorded places, taps, details and state."""

import json
from types import SimpleNamespace

import pytest

from semita.api import SearchIndex, address
from semita.api.models import (
    Bounds,
    Details,
    Location,
    Point,
    Settings,
    parse_levels,
    parse_locations,
)
from semita.api.route import RouteOptions, parse_answer
from semita.venue.facts import shown_rows
from semita.venue.state import RECENT, StateFile
from semita.venue.venue import Venue

SERVER = "https://40c3.c3nav.de"


@pytest.fixture
def venue(recorded):
    places = parse_locations(recorded("locations"))
    return Venue(
        SERVER,
        Settings.parse(recorded("settings")),
        Bounds.parse(recorded("bounds")["bounds"]),
        parse_levels(recorded("levels")),
        places,
        SearchIndex(parse_locations(recorded("locations_searchable"))),
    )


def test_main_levels_and_what_lies_on_them(venue):
    assert [level.id for level in venue.main_levels] == [2, 213, 214, 215, 216]
    assert venue.main_level(419) == 2
    assert venue.main_level(215) == 215


def test_labels_are_the_places_with_settings(venue):
    labels = {label.text: label for label in venue.labels()}
    assert labels["A1"].level == 2
    assert all(label.font_size for label in labels.values())


def test_categories_follow_the_search_order(venue):
    assert [place.title for place in venue.categories][:2] == ["WC", "Helpdesk"]


def test_a_group_has_a_pin_per_known_member(venue):
    group = venue.by_id[784]  # Helpdesk, one of its members is recorded
    assert [(m.level, m.x, m.y) for m in venue.markers(group)] == [(2, 240.71, 339.49)]
    assert venue.area(group, 215) == (2, (240.71, 339.49, 240.71, 339.49))
    assert venue.markers(venue.by_id[2]) == []
    assert venue.area(venue.by_id[2], 2) is None


def test_the_extent_of_points_is_on_one_level():
    points = [Point(1, 0, 5), Point(2, 10, 0), Point(2, 30, 20), Point(2, 20, 40)]
    assert Venue.extent(points, 1) == (1, (0, 5, 0, 5))
    assert Venue.extent(points, 3) == (2, (10, 0, 30, 40))
    assert Venue.extent([], 1) is None


def test_the_area_of_a_place_is_its_box(venue):
    level, (left, _bottom, right, _top) = venue.area(venue.by_id[3], 215)
    assert level == 2
    assert left < 262.84 < right


def test_a_tap_finds_points_near_it(venue):
    assert venue.nearest(2, 659, 300, 3, 5).id == 951
    assert venue.nearest(215, 659, 300, 3, 5) is None
    # Zoomed out, a finger covers half a hall: only the place itself counts.
    assert venue.nearest(2, 640, 300, -1, 60) is None


def test_a_hidden_name_is_not_tapped(venue):
    place = next(p for p in venue.places if p.label_settings and p.point)
    zoom = place.label_settings.min_zoom
    at = (place.point.level, place.point.x, place.point.y)
    assert venue.nearest(*at, zoom, 1) is place
    assert venue.nearest(*at, zoom - 0.1, 1) is not place


def test_a_point_from_the_server_lies_in_a_place(venue, recorded):
    point = Location.parse(recorded("location_custom"))
    assert venue.containing(point).id == 3
    point = Location.parse(recorded("location_custom") | {"areas": [274, 12345]})
    assert venue.containing(point).id == 274


def test_offline_a_point_describes_itself(venue):
    point = venue.bare_point(213, 10, 20)
    assert (point.id, point.subtitle) == ("c:0.5:10.00:20.00", "Level Z")
    assert venue.markers(point)[0].level == 213
    assert venue.around(2, 240, 340).id == 274
    assert venue.around(2, -500, 0) is None


def test_links_to_the_web(venue):
    hall, wc = venue.by_id[3], venue.by_id[476]
    assert venue.link(hall) == f"{SERVER}/l/ha1/"
    assert venue.route_link(hall, wc) == f"{SERVER}/r/ha1/s:476/"


def test_internal_rows_are_left_out(recorded):
    rows = shown_rows(Details.parse(recorded("location_display_274")))
    assert [label for label, _ in rows] == [
        "Space",
        "Location Groups",
        "Franchises",
        "Grid Squares",
    ]


def test_internal_rows_in_german():
    names = ("Typ", "Titel (Deutsch)", "Is das B1?", "Zugangs\u00adbeschr\u00e4nkung", "Öffnung")
    data = {"id": 1, "display": [[name, "x"] for name in names]}
    assert [label for label, _ in shown_rows(Details.parse(data))] == [names[3], "Öffnung"]


# State


@pytest.fixture
def file(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    return tmp_path / "semita" / address.folder(SERVER) / "state.json"


def test_state_survives_a_restart(file, recorded):
    state = StateFile(SERVER)
    assert (state.view, state.recent, state.options, state.form) == (None, [], None, ())
    state.view = (215, 1.5, 2.5, 3.0)
    answer = parse_answer(recorded("route_3_476"))
    state.form = answer.form
    state.options = RouteOptions().with_choice("waytype_1", "avoid")
    again = StateFile(SERVER)
    assert again.view == (215, 1.5, 2.5, 3.0)
    assert again.form == answer.form
    assert again.options.choice("waytype_1") == "avoid"
    assert StateFile("https://39c3.c3nav.de").view is None


def test_recent_places_without_points_and_people(file, venue, recorded):
    state = StateFile(SERVER)
    for place in (*venue.places, venue.by_id[3], venue.by_id[476], venue.by_id[3]):
        state.used(place)
    state.used(Location.parse(recorded("location_custom")))
    state.used(
        Location.parse(
            {"id": 1099, "title": "A", "locationtype": "dynamiclocation", "effective_slug": "a"}
        )
    )
    assert state.recent[:2] == [3, 476]
    assert len(state.recent) == RECENT
    assert "c:0" not in file.read_text()


def test_favourites_are_kept_by_id(file):
    first, second = (SimpleNamespace(id=name, title="Talk") for name in ("a", "b"))
    state = StateFile(SERVER)
    for event, favourite in ((first, True), (second, True), (first, True), (first, False)):
        state.mark(event, favourite)
        assert (event.id in StateFile(SERVER).favourites) is favourite
    state.mark(first, False)  # already none
    assert json.loads(file.read_text())["account"]["favourites"] == ["b"]
    assert StateFile("https://39c3.c3nav.de").favourites == []


def test_a_state_from_before_the_favourites(file):
    file.parent.mkdir(parents=True)
    old = {"level": 2, "view": [1, 2, 3], "recent": [3, 476], "locating": True}
    file.write_text(json.dumps({"version": 1, "account": old}))
    state = StateFile(SERVER)
    assert state.favourites == []
    state.mark(SimpleNamespace(id="a"), True)
    assert json.loads(file.read_text())["account"].items() >= (old | {"favourites": ["a"]}).items()


@pytest.mark.parametrize("kept", [None, 5, "abc", {"a": 1}, [1, None, ["x"], {}]])
def test_damaged_favourites_count_as_none(file, kept):
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps({"version": 1, "account": {"recent": [3], "favourites": kept}}))
    state = StateFile(SERVER)
    assert (state.favourites, state.recent) == ([], [3])
    state.mark(SimpleNamespace(id="a"), True)
    assert StateFile(SERVER).favourites == ["a"]


@pytest.mark.parametrize(
    "account",
    [
        {"level": "x", "view": [1], "recent": 5, "options": [1], "form": [[1]]},
        {"level": float("inf"), "view": [1, 2, 3], "form": [["mode", 5, [["a", 1]], "a"]]},
        {"level": 2, "view": [1, float("nan"), 3], "options": {"mode": ["x"]}},
        {"level": None, "view": "abc", "recent": ["c:0:1:2"], "options": "x", "form": 3},
    ],
)
def test_damaged_state_counts_as_none(file, account):
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps({"version": 1, "account": account}))
    state = StateFile(SERVER)
    assert (state.view, state.recent, state.options, state.form) == (None, [], None, ())


def test_an_absurd_zoom_is_limited(file):
    state = StateFile(SERVER)
    state.view = (2, 1.0, 2.0, 1e9)
    assert state.view == (2, 1, 2, 6)
