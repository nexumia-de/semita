"""The schedule in the window, with the invented venue and its invented
schedule at 14:20 of its first day."""

import gi
import pytest

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import GLib  # noqa: E402

from semita.api import Client  # noqa: E402
from semita.ui import times  # noqa: E402
from semita.ui.event_page import EventPage  # noqa: E402
from semita.ui.schedule_page import SchedulePage  # noqa: E402
from semita.window import Window  # noqa: E402
from tests import demo_schedule, demo_server  # noqa: E402
from tests.test_ui import until  # noqa: E402


@pytest.fixture
def server():
    server = demo_server.serve()
    yield server
    server.stop()


@pytest.fixture
def window(app, server, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("SEMITA_SCHEDULE", f"{server.url}/schedule.json")
    monkeypatch.setenv("SEMITA_NOW", "14:20")
    window = Window(app, Client(server.url, "en"))
    window.present()
    until(lambda: app.props.active_window is window)
    until(lambda: window.venue and window.venue.index and window.agenda.schedule)
    until(lambda: window.map.view.width)
    yield window
    window._loading.cancelled = True
    window.destroy()


def page_of(window, kind=SchedulePage):
    until(lambda: isinstance(window.navigation.get_visible_page(), kind))
    return window.navigation.get_visible_page()


def titles(page):
    return [row.event.title for row in page.rows]


def test_the_timeline_of_today(window):
    assert window.map_page.schedule_button.get_visible()
    window.lookup_action("schedule").activate(None)
    page = page_of(window)
    assert page._states.get_visible_child_name() == "events"
    names = [times.day_name(day.start) for day in window.agenda.schedule.days]
    assert [button.get_label() for button in page._buttons] == names
    assert page._buttons[0].get_active()
    today = [event for event in demo_schedule.EVENTS if not event[1].startswith("+")]
    assert titles(page) == [event[3] for event in today]
    # What runs at 14:20 is at the upper edge, the morning above it.
    until(lambda: page._scrolled.get_vadjustment().get_value() > 100)


def test_another_day(window):
    window.agenda.open_page()
    page = page_of(window)
    page._buttons[1].set_active(True)
    assert titles(page)[0] == "Elevators: a Love Story"
    assert len(page.rows) == 4
    until(lambda: page._scrolled.get_vadjustment().get_value() == 0)


def test_a_place_tells_what_runs_there_and_opens_its_timeline(app, window):
    hall = window.venue.find("hall-1")
    window.places.choose(hall)
    card = window.map_page.place_card
    assert card.schedule.get_visible()
    assert card._when.get_label() == "Now until 15:00"
    assert card._what.get_label() == "What the Stairs Know About You"
    window.lookup_action("place-schedule").activate(None)
    page = page_of(window)
    assert page.place is hall
    assert {row.event.room for row in page.rows} == {"Hall 1"}
    assert len(page.rows) == 5


def test_a_place_without_events_has_no_line(window):
    window.places.choose(window.venue.find("cafe"))
    assert not window.map_page.place_card.schedule.get_visible()
    window.places.close()
    assert not window.map_page.place_card.schedule.get_visible()


def test_from_an_event_to_its_place_on_the_map(window):
    window.agenda.open_page()
    page = page_of(window)
    row = next(row for row in page.rows if row.event.title == "Tiles All the Way Down")
    page._list.emit("row-activated", row)
    event_page = page_of(window, EventPage)
    assert event_page.event.room == "Hall 2"
    event_page.map_button.emit("clicked")
    until(lambda: window.navigation.get_visible_page() is window.map_page)
    assert window.places.place.slug == "hall-2"
    assert window.map_page.shown_bar == "place"


def test_an_event_that_is_not_on_the_map(window):
    late = next(e for e in window.agenda.schedule.events if e.room == "Somewhere Else")
    assert window.agenda.place_of(late) is None
    window.agenda.show_event(late)
    assert not hasattr(page_of(window, EventPage), "map_button")


def test_the_action_from_outside(app, window):
    app.activate_action("schedule", GLib.Variant("s", "workshop-a"))
    page = page_of(window)
    assert page.place.slug == "workshop-a"
    # Today's workshop is over at 14:20: the day with the next one.
    assert titles(page) == ["Build a Compass"]
    assert page._buttons[1].get_active()
    app.activate_action("schedule", GLib.Variant("s", ""))
    until(lambda: page_of(window).place is None)


def test_a_server_without_a_schedule_has_no_button(window, monkeypatch):
    monkeypatch.delenv("SEMITA_SCHEDULE")
    window.open(Client(window.client.server, "en"))
    assert not window.map_page.schedule_button.get_visible()
    assert not window.lookup_action("schedule").get_enabled()
    until(lambda: window.venue and window.venue.index)
    assert not window.lookup_action("schedule").get_enabled()
    assert window.agenda.schedule is None
    app = window.get_application()
    app.activate_action("schedule", GLib.Variant("s", ""))
    until(lambda: window.venue and window.venue.index)
    assert window.navigation.get_visible_page() is window.map_page


def test_no_schedule_and_trying_again(window, server):
    answer = server.answers.pop("GET /schedule.json")
    window.client.caches[0].clear()
    window.open(Client(server.url, "en"))
    until(lambda: window.venue and window.agenda.error)
    window.agenda.open_page()
    page = page_of(window)
    until(lambda: page._states.get_visible_child_name() == "problem")
    server.answers["GET /schedule.json"] = answer
    window.agenda.retry()
    until(lambda: page._states.get_visible_child_name() == "events")
