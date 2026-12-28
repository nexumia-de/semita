"""The recorded answers as typed values."""

import pytest

from semita.api import SearchIndex, address
from semita.api.models import (
    Bounds,
    Details,
    Geometry,
    Location,
    PlaceLink,
    Point,
    Settings,
    WebLink,
    custom_id,
    parse_levels,
    parse_locations,
)
from semita.api.route import NoRoute, RouteOptions, parse_answer


def test_settings(recorded):
    settings = Settings.parse(recorded("settings"))
    assert settings.initial_bounds == Bounds(98, 126, 765, 420)
    assert settings.initial_level == 2
    assert settings.tile_server == "https://tiles.40c3.c3nav.de/"
    assert Settings.parse({}) == Settings(None, None, None)


def test_levels(recorded):
    levels = parse_levels(recorded("levels"))
    main = [level for level in levels if level.on_top_of is None]
    assert [level.short_label for level in main] == ["0", "Z", "1", "2", "3"]
    assert custom_id(main[1], 262.84, 230.8) == "c:0.5:262.84:230.80"


def test_locations(recorded):
    data = recorded("locations")
    places = parse_locations(data)
    assert len(places) == len(data)
    hall = next(place for place in places if place.id == 3)
    assert (hall.title, hall.label, hall.slug) == ("Hall A1", "A1", "ha1")
    assert hall.point == Point(2, 262.84, 230.82)
    assert hall.label_settings.max_zoom == 1.8
    group = next(place for place in places if place.type == "locationgroup")
    assert group.point is None
    assert group.members


def test_unknown_types_and_fields_are_no_problem(recorded):
    hall = next(item for item in recorded("locations") if item["id"] == 3)
    data = [{**hall, "locationtype": "wormhole"}, {"id": 5}, None, {**hall, "new": [1]}]
    assert [place.id for place in parse_locations(data)] == [3]


def test_a_point_on_the_map(recorded):
    place = Location.parse(recorded("location_custom"))
    assert (place.id, place.level, place.space) == ("c:0:262.84:230.82", 2, 3)
    assert 1212 in place.nearby


def test_details_and_geometry(recorded):
    details = Details.parse(recorded("location_display_274"))
    rows = dict(details.rows)
    assert rows["Type"] == "Area"
    assert rows["Space"] == (PlaceLink(130, "s:130", "Central Entrance Ground Floor"),)
    assert [link.id for link in rows["Location Groups"]] == [784, 794]
    shape = Geometry.parse(recorded("location_geometry_274"))
    assert shape.level == 2
    ((outer,),) = shape.polygons()
    assert outer[0] == outer[-1] == [236.26, 340.9]


def test_details_with_web_links(recorded):
    data = recorded("location_display_274")
    assert Details.parse(data).external_url is None
    # No place of 40C3 has one; the shape is DisplayURL of the server source.
    link = {"title": "Open external URL", "url": "https://hub.example/a"}
    details = Details.parse({**data, "external_url": link, "display": [["Link", link]]})
    expected = WebLink("Open external URL", "https://hub.example/a")
    assert details.external_url == expected
    assert details.rows == (("Link", expected),)


def test_a_route_over_levels(recorded):
    route = parse_answer(recorded("route_3_476"))
    assert (route.origin.id, route.destination.id) == (3, 476)
    assert route.summary == "7 min 2 s (380 m)"
    assert len(route.items) == 52
    first, second, third = route.items[:3]
    assert (first.level, first.on_top_of, first.enters_level) == (2, None, True)
    assert (second.level, second.on_top_of, second.enters_level) == (419, 2, True)
    assert second.instructions == (("more_vert", "Go to A1 Escalator."),)
    assert (third.level, third.enters_level, third.waytype) == (419, False, 2)
    names = [option.name for option in route.form]
    assert names[:2] == ["mode", "walk_speed"]
    assert ("fastest", "fastest") in route.form[0].choices


def test_no_route(recorded):
    assert parse_answer(recorded("route_unreachable")) == NoRoute("Unreachable location.")


def test_route_options(recorded):
    options = RouteOptions.parse(recorded("route_options"))
    assert options.to_json() == recorded("route_options")
    changed = options.with_choice("waytype_1", "avoid_up").with_choice("mode", "shortest")
    assert changed.way_types["1"] == "avoid_up"
    assert changed.mode == "shortest"
    assert options.way_types["1"] == "allow"


def place(number, title, subtitle="Space", slug="", more=""):
    return Location.parse(
        {
            "id": number,
            "locationtype": "space",
            "effective_slug": slug or f"s:{number}",
            "title": title,
            "subtitle": subtitle,
            "add_search": more,
        }
    )


def test_search_ranks_like_the_web_client():
    index = SearchIndex(
        [
            place(1, "Info Desk Hall A"),
            place(2, "Hallway"),
            place(3, "Hall A1"),
            place(4, "Bar", "Space, Hall A1"),
            place(5, "Marshall"),
            place(6, "Hall A"),
            place(7, "Hall B"),
        ]
    )

    def ids(text, **options):
        return [found.id for found in index.search(text, **options)]

    # Title starts with the word, then whole words anywhere, then the shorter title.
    assert ids("hall") == [6, 7, 3, 2, 4, 1, 5]
    assert ids("HALL  a") == [6, 3, 7, 1, 4, 2, 5]  # "a" is in "Space"
    assert ids("a1 bar") == [4]
    assert ids("hall", limit=2) == [6, 7]
    assert ids("s:5") == [5]
    assert ids("nowhere") == ids(" ") == []


def test_search_in_recorded_places(recorded):
    index = SearchIndex(parse_locations(recorded("locations_searchable")))
    assert index.search("toilet")[0].id == 293
    german = SearchIndex(parse_locations(recorded("locations_searchable_de")))
    assert german.search("willkommen")[0].id == 794


def test_server_address():
    assert address.clean(" 40C3.c3nav.de/ ") == "https://40c3.c3nav.de"
    assert address.clean("https://40c3.c3nav.de/api/v2/") == "https://40c3.c3nav.de"
    assert address.clean("http://localhost:8000") == "http://localhost:8000"
    for wrong in ("", "http://40c3.c3nav.de", "ftp://a.example", "https://me:pw@a.example"):
        with pytest.raises(address.AddressError):
            address.clean(wrong)


def test_every_address_has_its_own_folder():
    assert address.folder("https://40c3.c3nav.de") == "40c3.c3nav.de"
    others = {
        address.folder(f"https://{name}") for name in ("a.example:1", "a.example/x", "a.example")
    }
    assert len(others) == 3
    assert not any("/" in name or ":" in name for name in others)


@pytest.mark.parametrize(
    ("url", "kept"),
    [
        ("https://events.ccc.de/hub/", True),
        ("http://example.org", True),
        ("file:///etc/passwd", False),
        ("https:///etc/passwd", False),
        ("tel:+49123", False),
        ("javascript:alert(1)", False),
        ("https://[broken", False),
        ("https://a.example/\nx", False),
        ("//example.org/", False),
        (None, False),
    ],
)
def test_only_links_to_web_pages_are_kept(url, kept):
    link = {"title": "Hub", "url": url}
    details = Details.parse({"id": 1, "external_url": link, "display": [["Web", link]]})
    assert (details.external_url is not None) == kept
    assert (details.rows[0][1] is not None) == kept
