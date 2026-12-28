"""The day and the event at the current time, in the invented schedule of
28 and 29 December. Its days end at 6:00; a workshop is open from 10:00 to
22:00."""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from semita.schedule import current_day, current_event, parse
from tests import demo_schedule


def of_days(data):
    schedule = parse(data)
    return [(day, schedule.of_day(day)) for day in schedule.days]


@pytest.fixture
def data():
    return demo_schedule.build(date(2026, 12, 28))


@pytest.fixture
def listed(data):
    return of_days(data)


def at(text):
    """ "28 14:20" at the event."""
    return datetime.strptime(f"2026-12-{text}", "%Y-%m-%d %H:%M").replace(tzinfo=demo_schedule.ZONE)


@pytest.mark.parametrize(
    ("now", "day", "title"),
    [
        ("28 08:00", 1, "Opening"),  # before the first event of the day
        ("28 10:00", 1, "Opening"),
        ("28 12:00", 1, "Solder Your First Badge"),  # began last, at 11:30
        ("28 14:20", 1, "What the Stairs Know About You"),  # not the open workshop
        ("28 14:30", 1, "Lightning Talks"),  # what began at 14:00 is above it
        ("28 17:45", 1, "The Great Quiz"),  # 17:00 to 17:40 is over
        ("28 23:59", 1, "Music Until Late"),
        ("29 00:30", 2, "Elevators: a Love Story"),  # the day is on until 6:00, but over
        ("29 11:50", 2, "Elevators: a Love Story"),
        ("29 12:30", 2, "Build a Compass"),
        ("29 23:00", 2, "Closing"),  # nothing comes any more: the last one
    ],
)
def test_what_is_at_the_current_time(listed, now, day, title):
    found = current_day(listed, at(now))
    assert found.number == day
    assert current_event(dict(listed)[found], at(now)).title == title


def test_of_those_that_began_together_the_first_still_running(listed):
    today = listed[0][1]
    # At 14:50 the 40 minutes in Hall 2 are over, so are they all at 15:00.
    without_talks = [event for event in today if event.title != "Lightning Talks"]
    assert current_event(without_talks, at("28 14:50")).room == "Hall 1"
    in_hall_2 = [event for event in without_talks if event.room != "Hall 1"]
    assert current_event(in_hall_2, at("28 14:30")).title == "Tiles All the Way Down"
    assert current_event(in_hall_2, at("28 14:50")).title == "Paper Maps for Beginners"


@pytest.mark.parametrize(("now", "day"), [("01 12:00", 1), ("31 12:00", 2)])
def test_before_and_after_the_event_the_nearest_day(listed, now, day):
    found = current_day(listed, at(now))
    assert found.number == day
    assert not found.holds(at(now))  # so the timeline starts at its top


def test_an_event_that_lasts_into_the_next_day_does_not_hold_the_day(data):
    rooms = data["schedule"]["conference"]["days"][0]["rooms"]
    rooms["Somewhere Else"][-1]["duration"] = "10:00"  # until 8:00
    listed = of_days(data)
    assert current_day(listed, at("29 05:30")).number == 1
    assert current_day(listed, at("29 07:00")).number == 2


def test_days_without_events_are_passed_over(listed):
    (first, events), (second, _none) = listed
    assert current_day([(first, events), (second, [])], at("29 12:00")) is first
    assert current_day([(first, []), (second, events)], at("28 12:00")) is second
    assert current_day([(first, []), (second, [])], at("28 12:00")) is None


@pytest.mark.parametrize("zone", [UTC, timezone(timedelta(hours=-8)), timezone(timedelta(hours=9))])
def test_the_time_zone_of_the_device_does_not_matter(listed, zone):
    now = at("28 14:20").astimezone(zone)
    day = current_day(listed, now)
    assert day.number == 1
    assert current_event(dict(listed)[day], now).title == "What the Stairs Know About You"
