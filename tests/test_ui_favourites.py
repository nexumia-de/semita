"""Favourites in the schedule: the star of an event, the swipe to the left
that does the same, and what stays of them. Without a touch device, the
signals of the gesture are given by hand."""
# ruff: noqa: F811

import gc

import gi
import pytest

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from semita.ui.event_page import EventPage  # noqa: E402
from semita.venue.state import StateFile  # noqa: E402
from tests.test_ui import until  # noqa: E402
from tests.test_ui_event_list import (  # noqa: E402, F401
    BESIDE,
    NOW,
    SEEN,
    edge,
    frames,
    long_day,
    opened,
    renew,
    rest,
    scroll,
)
from tests.test_ui_schedule import page_of, server, window  # noqa: E402, F401


def row_of(page, title=NOW):
    return next(row for row in page.rows if row.event.title == title)


def shown(star):
    return star.get_icon_name(), star.get_tooltip_text()


OFF = "non-starred-symbolic", "Add to Favorites"
ON = "starred-symbolic", "Remove from Favorites"


def pull(page, row, *movements):
    """A finger goes down on `row` and moves to each of `movements`, seen
    from there. It stays down."""
    until(lambda: row.get_height())
    drag = gesture(page._list, Gtk.GestureDrag)
    drag.emit("drag-begin", 100, row.compute_bounds(page._list)[1].get_y() + 5)
    for movement in movements:
        drag.emit("drag-update", *movement)
    return drag


def swipe_by(page, row, *movements):
    """The same, and the finger lets go."""
    pull(page, row, *movements).emit("drag-end", *movements[-1])
    until(lambda: row._icon is None)
    assert row._distance == 0


def gesture(widget, kind):
    return next(c for c in widget.observe_controllers() if isinstance(c, kind))


def test_the_star_marks_and_unmarks(window):
    page = opened(window)
    row = row_of(page)
    assert shown(row.star) == OFF
    row.star.emit("clicked")
    assert window.state.favourites == [row.event.id]
    assert shown(row.star) == ON
    assert [other for other in page.rows if other.star.favourite] == [row]
    row.star.emit("clicked")
    assert window.state.favourites == []
    assert shown(row.star) == OFF
    assert window.navigation.get_visible_page() is page


def test_the_star_is_a_target_for_a_thumb(window):
    page = opened(window)
    until(lambda: page.rows[0].get_height())
    for row in page.rows:
        assert row.star.get_width() >= 44
        assert row.star.get_height() >= 44
    assert page.measure(Gtk.Orientation.HORIZONTAL, -1).minimum <= 360


@pytest.mark.parametrize(
    ("movements", "marks"),
    [
        ([(-9, 1), (-30, 4), (-80, 9)], True),
        ([(-30, 0), (-300, 60)], True),  # once it is one, the way is free
        ([(-30, 0), (-79, 0)], False),  # let go too early
        ([(-30, 0), (-120, 0), (-20, 0)], False),  # and back again
        ([(-3, 20), (-120, 20)], False),  # scrolls first
        ([(-30, 20), (-120, 20)], False),  # slanted
        ([(20, 0), (-120, 0)], False),  # back to the map first
        ([(9, 3), (-9, 3)], False),  # a tap that wobbles
    ],
)
def test_a_swipe_to_the_left_marks(window, movements, marks):
    page = opened(window)
    row = row_of(page)
    swipe_by(page, row, *movements)
    assert window.state.favourites == ([row.event.id] if marks else [])
    assert shown(row.star) == (ON if marks else OFF)
    assert window.navigation.get_visible_page() is page


def test_a_second_swipe_unmarks(window):
    page = opened(window)
    row = row_of(page)
    swipe_by(page, row, (-100, 0))
    swipe_by(page, row, (-100, 0))
    assert window.state.favourites == []
    assert shown(row.star) == OFF


def test_the_star_behind_the_row_is_what_letting_go_makes_of_it(window):
    page = opened(window)
    row = row_of(page)
    drag = pull(page, row, (-20, 0))
    assert (row._distance, row._icon.get_icon_name()) == (4, OFF[0])
    drag.emit("drag-update", -80, 0)
    assert (row._distance, row._icon.get_icon_name()) == (64, ON[0])
    assert row._icon.has_css_class("semita-strong")
    drag.emit("drag-update", -300, 0)
    assert row._distance == row.ROOM
    drag.emit("drag-update", -60, 0)
    assert (row._distance, row._icon.get_icon_name()) == (44, OFF[0])
    assert not row._icon.has_css_class("semita-strong")
    row.do_snapshot(Gtk.Snapshot())  # GTK would only print an error
    assert not window.state.favourites
    drag.emit("drag-end", -60, 0)


def test_a_finger_that_moves_costs_no_layout(window):
    page = opened(window)
    row = row_of(page)
    until(lambda: edge(page) == (NOW, 0))
    drag = pull(page, row, (-20, 0))
    rest(page)
    done = []
    for phase in ("layout", "paint"):
        window.get_frame_clock().connect(phase, lambda *_, phase=phase: done.append(phase))
    for dx in range(-24, -76, -8):
        count = len(done)
        drag.emit("drag-update", dx, 0)
        until(lambda count=count: len(done) > count)
    drag.emit("cancel", None)
    assert set(done) == {"paint"}


def test_a_swipe_that_something_else_takes_over(window):
    """The end comes after it, as from GTK."""
    page = opened(window)
    row = row_of(page)
    drag = pull(page, row, (-100, 0))
    drag.emit("cancel", None)
    drag.emit("drag-end", -100, 0)
    until(lambda: row._icon is None)
    assert window.state.favourites == []


def test_beside_the_rows_is_nothing_to_pull(window):
    page = opened(window)
    drag = gesture(page._list, Gtk.GestureDrag)
    drag.emit("drag-begin", 100, 1e6)
    drag.emit("drag-update", -100, 0)
    drag.emit("drag-end", -100, 0)
    assert window.state.favourites == []


def test_mirrored_where_the_swipe_back_is(window):
    page = opened(window)
    page._list.set_direction(Gtk.TextDirection.RTL)
    row = row_of(page)
    swipe_by(page, row, (-100, 0))
    assert window.state.favourites == []
    swipe_by(page, row, (100, 0))
    assert window.state.favourites == [row.event.id]


def test_the_page_of_an_event_says_the_same(window):
    page = opened(window)
    row = row_of(page)
    page._list.emit("row-activated", row)
    star = page_of(window, EventPage).star
    assert not star.favourite
    star.emit("clicked")
    assert star.favourite
    assert star.get_tooltip_text() == ON[1]
    assert shown(row.star) == ON
    window.navigation.pop()
    page_of(window)
    row.star.emit("clicked")
    page._list.emit("row-activated", row)
    assert not page_of(window, EventPage).star.favourite


def test_favourites_are_there_the_next_time(window, server):
    page = opened(window)
    event = row_of(page).event
    row_of(page).star.emit("clicked")
    assert StateFile(window.client.server).favourites == [event.id]
    renew(window, server)
    assert [row.event.id for row in page.rows if row.star.favourite] == [event.id]
    window.navigation.pop()
    page = opened(window, window.venue.find("hall-1"))
    assert [row.event.id for row in page.rows if row.star.favourite] == [event.id]


def test_marking_leaves_the_list_where_it_is(window):
    """Also with a row that is only partly there, and the focus elsewhere."""
    page = opened(window)
    until(lambda: edge(page) == (NOW, 0))
    scroll(page)
    focus = window.get_focus()
    drawn = frames(window, page)
    assert not row_of(page, SEEN).star.get_focus_on_click()
    row_of(page, SEEN).star.emit("clicked")
    swipe_by(page, row_of(page, BESIDE), (-100, 0))
    rest(page)
    assert len(window.state.favourites) == 2
    assert set(drawn) == {(SEEN, -20)}
    assert window.get_focus() is focus


def test_newer_data_during_a_swipe(window, server):
    """The event is marked although its row is another one by then."""
    page = opened(window)
    until(lambda: edge(page) == (NOW, 0))
    row = row_of(page)
    drag = pull(page, row, (-90, 0))
    renew(window, server)
    drag.emit("drag-update", -100, 0)
    drag.emit("drag-end", -100, 0)
    until(lambda: row._icon is None)
    assert row_of(page) is not row
    assert shown(row_of(page).star) == ON
    rest(page)
    assert edge(page) == (NOW, 0)


def closed_during_a_swipe(window, let_go):
    page = opened(window)
    until(lambda: edge(page) == (NOW, 0))
    row = row_of(page)
    drag = pull(page, row, (-60, 0))
    if let_go:
        drag.emit("drag-end", -60, 0)
    assert row._icon
    window.navigation.pop()
    return page.weak_ref(), row.weak_ref()


@pytest.mark.parametrize("let_go", [True, False])
def test_a_timeline_closed_during_a_swipe_is_freed(window, let_go, monkeypatch):
    """Also while the row is still on its way back."""
    monkeypatch.setattr(gc, "collect", lambda *_: 0)
    gone = closed_during_a_swipe(window, let_go)
    until(lambda: [ref() for ref in gone] == [None, None])


def test_the_first_pixels_do_not_make_a_swipe_scroll(window):
    """Nor keep a finger from scrolling: GTK's scroller waits (scroller.py)."""
    pan = gesture(opened(window)._scrolled, Gtk.GesturePan)
    heard = []
    pan.connect("drag-update", lambda _pan, *way: heard.append(way))
    pan.emit("drag-update", 0, 1)
    pan.emit("drag-update", -9, 1)
    assert heard == [(-9, 1)]
