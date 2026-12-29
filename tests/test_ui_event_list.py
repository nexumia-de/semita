"""Where the timeline stands: at the current time when it opens, then where
the user left it. The invented schedule of today at 14:20, with a day longer
than a page."""
# ruff: noqa: F811

import gc
import time
from datetime import timedelta

import gi
import pytest

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from semita import development  # noqa: E402
from semita.ui.event_page import EventPage  # noqa: E402
from tests import demo_schedule  # noqa: E402
from tests.test_ui import until  # noqa: E402
from tests.test_ui_schedule import page_of, server, window  # noqa: E402, F401

NOW = "What the Stairs Know About You"  # from 14:00 on
SEEN = "Finding the Way Without a Satellite"  # at 11:00, as is the next
BESIDE = "Maps of Buildings Nobody Has Drawn Yet"


@pytest.fixture(autouse=True)
def long_day(server):
    server.answers["GET /schedule.json"] = (200, build(), {})


def build(change=lambda rooms: None):
    """Four short breaks in each hour. `change` gets the rooms of the day."""
    data = demo_schedule.build()
    rooms = data["schedule"]["conference"]["days"][0]["rooms"]
    for hour in range(10, 24):
        for minute in (40, 45, 50, 55):
            add(rooms, f"{hour}:{minute}", "00:05", f"Break at {hour}:{minute}")
    change(rooms)
    return data


def add(rooms, start="10:30", duration="00:20", title="Added"):
    event = rooms["Hall 1"][0]
    date = event["date"].replace("T10:00", f"T{start}")
    event = event | {"guid": title, "date": date, "duration": duration, "title": title}
    rooms["Workshop A"].append(event | {"room": "Workshop A"})


def cancel(rooms):
    del rooms["Hall 2"][0]


def move(rooms):
    event = rooms["Hall 2"][0]
    event["date"] = event["date"].replace("T11:", "T19:")


def opened(window, place=None):
    """The timeline after a tap on its button, which takes the focus."""
    window.map_page.schedule_button.grab_focus()
    window.agenda.open_page(place)
    return page_of(window)


def top_of(row, page):
    return row.compute_bounds(page._scrolled)[1].get_y()


def edge(page):
    """What is at the upper edge, and how far below the edge it begins. None
    while the rows have no size."""
    for row in page.rows:
        if top_of(row, page) + row.get_height() > 0:
            return row.event.title, top_of(row, page)
    return None


def frames(window, page):
    """The edge() in each frame that is drawn from now on."""
    drawn = []
    window.get_frame_clock().connect("paint", lambda *_: drawn.append(edge(page)))
    return drawn


def rest(page):
    """The rows have a size, and GTK has had the 0.2 s that it takes to
    scroll to a focus that has moved."""
    until(lambda: edge(page))
    end = time.monotonic() + 0.3
    until(lambda: time.monotonic() > end)


def scroll(page):
    """By hand, so that 20 pixels of SEEN are above the edge. A finger does
    not leave it at a whole one; GTK draws it there."""
    row = next(row for row in page.rows if row.event.title == SEEN)
    place = page._scrolled.get_vadjustment()
    place.set_value(place.get_value() + top_of(row, page) + 20.5)
    until(lambda: edge(page) == (SEEN, -20))


def renew(window, server, change=add):
    """The server has a newer schedule. The copy on disk comes first, so the
    list is filled twice."""
    server.answers["GET /schedule.json"] = (200, build(change), {})
    old = window.agenda.schedule
    window.agenda.load()
    until(lambda: window.agenda.schedule != old)


def test_no_frame_shows_it_elsewhere(window):
    page = opened(window)
    drawn = frames(window, page)
    until(lambda: drawn)
    rest(page)
    assert set(drawn) == {(NOW, 0)}
    # The keys go on from there.
    assert window.get_focus().event.title == NOW


def test_the_timeline_of_a_place(window):
    page = opened(window, window.venue.find("workshop-a"))
    until(lambda: edge(page) == ("Break at 14:40", 0))


def test_the_first_start(window, monkeypatch):
    """The page is there and says that it loads when the schedule arrives."""
    agenda = window.agenda
    schedule, agenda.schedule = agenda.schedule, None
    monkeypatch.setattr(agenda, "load", lambda: None)
    page = opened(window)
    drawn = frames(window, page)
    until(lambda: drawn)
    assert page._states.get_visible_child_name() == "loading"
    agenda._arrived(window.client, schedule, None, True)
    drawn.clear()
    until(lambda: drawn)
    rest(page)
    assert set(drawn) == {(NOW, 0)}
    assert window.get_focus().event.title == NOW


def test_newer_data_before_the_first_frame(window):
    page = opened(window)
    drawn = frames(window, page)
    window.agenda.venue_changed()
    until(lambda: drawn)
    rest(page)
    assert set(drawn) == {(NOW, 0)}


def test_a_layout_that_was_put_off(window):
    """As GTK may on X11 while the window changes its size: it gives the
    signal, but the rows have no size yet."""
    page = opened(window)
    page._list._laid_out(None)
    until(lambda: edge(page))
    assert edge(page) == (NOW, 0)


def test_opened_again_it_is_at_the_time_of_then(window, monkeypatch):
    page = opened(window)
    until(lambda: edge(page) == (NOW, 0))
    scroll(page)
    rest(page)
    assert edge(page) == (SEEN, -20)
    window.navigation.pop()
    monkeypatch.setenv("SEMITA_NOW", "12:35")
    page = opened(window)
    until(lambda: edge(page) == ("A Short History of Door Signs", 0))


def test_in_the_morning_at_the_top_and_at_night_at_the_end(window, monkeypatch):
    monkeypatch.setenv("SEMITA_NOW", "08:00")
    page = opened(window)
    place = page._scrolled.get_vadjustment()
    until(lambda: place.get_upper() > place.get_page_size() > 1)
    assert place.get_value() == 0
    window.navigation.pop()
    monkeypatch.setenv("SEMITA_NOW", "23:59")
    page = opened(window)
    place = page._scrolled.get_vadjustment()
    until(lambda: place.get_value() == place.get_upper() - place.get_page_size() > 0)


def test_after_the_event_at_the_top(window, server, monkeypatch):
    """Not at the end of its last day, which is the long one here."""
    data = build()
    data["schedule"]["conference"]["days"].pop()
    server.answers["GET /schedule.json"] = (200, data, {})
    window.agenda.load()
    until(lambda: len(window.agenda.schedule.days) == 1)
    now = development.now
    monkeypatch.setattr(development, "now", lambda zone: now(zone) + timedelta(days=5))
    page = opened(window)
    place = page._scrolled.get_vadjustment()
    until(lambda: place.get_upper() > place.get_page_size() > 1)
    rest(page)
    assert place.get_value() == 0


def test_another_day_starts_at_its_top_and_today_at_the_current_time(window):
    page = opened(window)
    until(lambda: edge(page) == (NOW, 0))
    page._buttons[1].set_active(True)
    until(lambda: page.rows[0].get_height())
    assert page._scrolled.get_vadjustment().get_value() == 0
    page._buttons[0].set_active(True)
    until(lambda: edge(page) == (NOW, 0))


@pytest.mark.parametrize(("change", "there"), [(add, SEEN), (cancel, BESIDE), (move, BESIDE)])
def test_newer_data_leaves_what_the_user_sees(window, server, change, there):
    """Also with the focus far below, where it was when the page opened."""
    page = opened(window)
    until(lambda: edge(page) == (NOW, 0))
    scroll(page)
    assert top_of(window.get_focus(), page) > page._scrolled.get_height()
    drawn = frames(window, page)
    renew(window, server, change)
    rest(page)
    assert set(drawn) <= {(SEEN, -20), (there, -20)}
    assert edge(page) == (there, -20)
    assert page._scrolled.get_vadjustment().get_value().is_integer()
    assert window.get_focus().event.title == NOW


def test_newer_data_behind_another_window(window, server):
    """The focus stays with its event then, too."""
    page = opened(window)
    until(lambda: edge(page) == (NOW, 0))
    other = Gtk.Window()
    other.present()
    until(lambda: not window.is_active())
    renew(window, server)
    rest(page)
    other.destroy()
    assert edge(page) == (NOW, 0)
    assert window.get_focus() in page.rows  # not on the back button
    assert window.get_focus().event.title == NOW


def test_at_the_top_newer_data_is_seen(window, server, monkeypatch):
    monkeypatch.setenv("SEMITA_NOW", "08:00")
    page = opened(window)
    until(lambda: page.rows[0].get_height())
    renew(window, server, lambda rooms: add(rooms, "09:00"))
    until(lambda: page.rows[0].get_height())
    assert edge(page) == ("Added", 12)


def test_back_from_an_event_it_is_where_it_was(window, server):
    page = opened(window)
    until(lambda: edge(page) == (NOW, 0))
    scroll(page)
    page._list.emit("row-activated", page.rows[3])
    page_of(window, EventPage)
    until(lambda: not page.get_mapped())
    renew(window, server)
    window.navigation.pop()
    until(lambda: page.rows[0].get_height())
    rest(page)
    assert edge(page) == (SEEN, -20)


def closed(window, seen):
    """References to a timeline that was opened and closed again, with or
    without having been `seen`."""
    page = opened(window)
    if seen:
        until(lambda: edge(page) == (NOW, 0))
    window.navigation.pop()
    return page.weak_ref(), page._list.weak_ref()


@pytest.mark.parametrize("seen", [True, False])
def test_a_closed_timeline_is_freed(window, seen, monkeypatch):
    """At once, without Python's cycle collector."""
    monkeypatch.setattr(gc, "collect", lambda *_: 0)
    gone = closed(window, seen)
    until(lambda: [ref() for ref in gone] == [None, None])
