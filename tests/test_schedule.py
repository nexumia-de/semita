"""The schedule without widgets: the recorded extract of 40C3, its rooms on
the map, and the texts for its times."""

from datetime import datetime, timedelta

import pytest

from semita.api import models
from semita.schedule import match, parse, sources
from semita.ui import times
from tests import demo_schedule


@pytest.fixture
def schedule(recorded):
    return parse(recorded("schedule"))


@pytest.fixture
def places(recorded):
    return models.parse_locations(recorded("schedule_places"))


def at(text):
    return datetime.fromisoformat(f"2026-12-28T{text}:00+01:00")


def test_events_are_in_the_order_of_their_start(schedule):
    assert schedule.title == "40th Chaos Communication Congress"
    assert len(schedule.events) == 9
    starts = [event.start for event in schedule.events]
    assert starts == sorted(starts)
    first = schedule.events[0]
    assert (first.room, first.start, first.end) == ("access", at("11:00"), at("11:40"))
    assert first.track == "Ethics, Society and Politics"
    assert first.url.startswith("https://events.ccc.de/congress/2026/hub/event/")


def test_a_day_ends_in_the_morning_of_the_next(schedule):
    assert [day.number for day in schedule.days] == [1, 2, 3, 4]
    second = schedule.days[1]
    assert second.holds(at("23:30") + timedelta(hours=3))
    assert len(schedule.of_day(second)) == 8
    assert schedule.day_at(at("12:00")) is second
    assert schedule.day_at(at("12:00") - timedelta(days=30)) is schedule.days[0]
    assert schedule.day_at(at("12:00") + timedelta(days=30)) is schedule.days[-1]


def test_rooms_are_found_on_the_map(schedule, places):
    found = {room: place.title for room, place in match(schedule, places).items()}
    # By the room's id, by its name and by the assembly that runs it.
    assert found == {"access": "access", "c3lounge": "c3lounge", "c-tage": "c-base"}


def test_a_group_or_level_is_no_room(schedule, recorded):
    entry = recorded("schedule_places")[1] | {"point": None, "locationtype": "locationgroup"}
    assert "access" not in match(schedule, models.parse_locations([entry]))


@pytest.mark.parametrize(
    "broken",
    [{}, {"schedule": {"conference": {}}}, {"schedule": {"conference": {"days": [{}]}}}],
)
def test_another_file_is_no_schedule(broken):
    with pytest.raises((KeyError, ValueError, TypeError)):
        parse(broken)


def test_a_day_without_a_time_zone_is_refused(recorded):
    data = recorded("schedule")
    data["schedule"]["conference"]["days"][0]["day_start"] = "2026-12-27T06:00:00"
    with pytest.raises(ValueError):
        parse(data)


@pytest.mark.parametrize(
    "change",
    [
        {"room": None},
        {"title": None},
        {"duration": None},
        {"duration": "soon"},
        {"date": "2026-12-28T11:00:00"},
    ],
)
def test_an_event_the_app_cannot_read_is_left_out(recorded, change):
    data = recorded("schedule")
    data["schedule"]["conference"]["days"][1]["rooms"]["access"][0].update(change)
    data["schedule"]["conference"]["rooms"].append({"name": None})
    schedule = parse(data)
    assert len(schedule.events) == 8
    assert len(schedule.rooms) == 4


def test_people_may_be_missing_and_an_event_may_last_days(recorded):
    data = recorded("schedule")
    event = data["schedule"]["conference"]["days"][1]["rooms"]["access"][0]
    event.update({"persons": None, "duration": "1:02:30"})
    first = parse(data).events[0]
    assert first.people == ()
    assert first.end - first.start == timedelta(days=1, hours=2, minutes=30)


def test_only_web_pages_are_links(recorded):
    data = recorded("schedule")
    data["schedule"]["conference"]["days"][1]["rooms"]["access"][0]["url"] = "file:///etc/passwd"
    assert parse(data).events[0].url is None


def test_known_events_have_a_schedule():
    assert sources.schedule_address("https://40c3.c3nav.de").endswith("/2026/schedule.json")
    assert sources.schedule_address("https://map.example.org") is None


def test_what_comes_next(schedule):
    here = [event for event in schedule.events if event.room == "access"]
    assert times.coming(here, at("10:00")) == ("Next at 11:00", here[0])
    assert times.coming(here, at("11:10")) == ("Now until 11:40", here[0])
    assert times.coming(here, at("11:40")) == ("Next at 11:55", here[1])
    assert times.coming(here, at("20:00")) == ("Next on Tue 29 at 11:00", here[2])
    assert times.coming(here, at("20:00") + timedelta(days=2)) is None
    assert times.span(here[0]) == "Mon 28 Dec, 11:00 – 11:40"


def test_the_demo_schedule_is_of_today():
    today = datetime(2027, 3, 1, tzinfo=demo_schedule.ZONE).date()
    schedule = parse(demo_schedule.build(today))
    assert [day.start.day for day in schedule.days] == [1, 2]
    assert len(schedule.events) == len(demo_schedule.EVENTS)
    assert {room.name for room in schedule.rooms} == set(demo_schedule.ROOMS)
