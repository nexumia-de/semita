"""Recorded routes as lines per level and steps."""

from dataclasses import replace

import pytest

from semita.api.models import parse_levels
from semita.api.route import parse_answer
from semita.map.overlays import DESTINATION, ORIGIN
from semita.venue.itinerary import Itinerary, distance_text
from semita.venue.venue import Venue


@pytest.fixture
def make(recorded):
    venue = Venue("https://c3nav.example", None, None, parse_levels(recorded("levels")))

    def make(name, **changes):
        return Itinerary(replace(parse_answer(recorded(name)), **changes), venue)

    return make


def test_lines_on_every_main_level(make):
    lines = make("route_3_476").lines
    # Escalator up is a link on both levels, then stairs and elevator.
    assert [(line.level, line.link) for line in lines] == [
        *((2, None), (2, 214), (214, 2)),
        *((214, None), (214, 2), (2, 214)),
        *((2, None), (2, 215), (215, 2)),
        (215, None),
    ]
    assert lines[1].points == lines[2].points
    assert len(lines[7].points) == 2  # the elevator goes straight
    assert not any(line.dashed for line in lines)


def test_steps_with_the_way_they_describe(make):
    itinerary = make("route_3_476")
    steps = itinerary.steps
    stairs = next(step for step in steps if step.icon.startswith("stairs"))
    assert stairs.level == 2
    assert stairs.distance == pytest.approx(17.7, abs=1)
    elevator = next(step for step in steps if step.icon.startswith("elevator"))
    assert elevator.level == 2
    assert steps[-1].icon == "done"
    assert len(steps[-1].points) == 1
    assert steps[0].bounds[0] <= steps[0].bounds[2]
    total = sum(step.distance for step in steps)
    assert total == pytest.approx(itinerary.route.distance, rel=0.05)


def test_ends_of_areas_are_where_the_way_ends(make):
    itinerary = make("route_3_476")
    start, end = itinerary.markers
    items = itinerary.route.items
    assert (start.kind, start.level, start.x) == (ORIGIN, 2, items[0].x)
    assert (end.kind, end.level, end.x) == (DESTINATION, 215, items[-1].x)


def test_a_point_is_joined_to_the_way(make):
    route = make("route_3_274").route
    itinerary = make("route_3_274", origin=replace(route.origin, type="poi"))
    *_, dashed = itinerary.lines
    assert dashed.dashed
    assert dashed.points[0] == (route.origin.point.x, route.origin.point.y)
    assert itinerary.markers[0].x == route.origin.point.x


def test_without_items_a_direct_line(make):
    itinerary = make("route_3_274", items=())
    assert [(line.level, line.dashed) for line in itinerary.lines] == [(2, True)]
    assert itinerary.steps == ()
    assert itinerary.start[0] == 2


def test_a_way_that_never_reaches_a_main_level(make):
    items = make("route_3_476").route.items
    landing = [replace(items[0], level=419, on_top_of=2, x=float(x)) for x in (1, 2, 3)]
    landing[1:] = [replace(item, enters_level=False) for item in landing[1:]]
    lines = make("route_3_476", items=tuple(landing)).lines
    assert {line.level for line in lines} == {2}


@pytest.mark.parametrize(
    ("metres", "text"),
    [(0.4, "1 m"), (7.6, "8 m"), (23, "25 m"), (380.2, "380 m"), (1234, "1.2 km")],
)
def test_distance_text(metres, text):
    assert distance_text(metres) == text
