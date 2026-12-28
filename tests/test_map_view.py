"""The widget in a real window with synthetic tiles."""

import gc
import threading
import time
from types import SimpleNamespace

import gi
import pytest

gi.require_version("Gtk", "4.0")
from gi.repository import GLib  # noqa: E402

from semita.map import FloorSwitcher, Position  # noqa: E402
from semita.map.gestures import speed  # noqa: E402
from semita.window import Window  # noqa: E402
from tests import demo_map  # noqa: E402
from tests.synthetic_tiles import tile_reply  # noqa: E402


def until(condition):
    end = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < end, "nothing happened"
        GLib.MainContext.default().iteration(False)
        time.sleep(0.002)


class Shown:
    def __init__(self, app, **options):
        self.errors = []
        self.threads = set()
        self.map = demo_map.map_view(fetch=self.fetch, **options)
        self.window = Window(app)
        self.window.show_map(self.map)
        self.window.present()
        until(lambda: self.map.view.width)

    def fetch(self, url, renew):
        self.threads.add(threading.current_thread())
        return tile_reply(url)

    def loaded(self):
        load = self.map._loader
        return load._wanted and all(load.get(tile) for tile in load._wanted)

    def settle(self):
        until(lambda: self.map.motion._animation is None)


@pytest.fixture
def shown(app):
    shown = Shown(app)
    yield shown
    shown.window.destroy()


def switcher(widget):
    if isinstance(widget, FloorSwitcher):
        return widget
    child = widget.get_first_child()
    while child:
        if found := switcher(child):
            return found
        child = child.get_next_sibling()
    return None


def test_starts_at_the_initial_bounds_and_loads_tiles_in_threads(shown):
    left, bottom, right, top = shown.map.view.area
    assert left < 98 < 765 < right
    assert bottom < 126 < 420 < top
    assert shown.map.level == 2
    until(shown.loaded)
    assert threading.main_thread() not in shown.threads


def test_draws_everything_on_every_level(shown):
    demo_map.fill(shown.map)
    until(shown.loaded)
    for level in (215, 2):
        shown.map.set_level(level)
        shown.map.centre_on(400, 300, zoom=2)
        shown.settle()
        until(shown.loaded)
    assert len(shown.map._spots.boxes(2)) == 2
    assert set(shown.map._spots._discs) == {"semita-toilets-symbolic", "no-such-icon", None}
    shown.map.set_route([])
    shown.map.set_spots([])
    shown.map.set_markers([])
    shown.map.set_highlight()
    shown.map.set_position(None)
    shown.map.set_labels([])


def test_floor_switcher_follows_and_sets_the_level(shown):
    buttons = switcher(shown.window).buttons
    # Lowest level last, by altitude.
    assert list(buttons) == [216, 215, 214, 213, 2]
    before = shown.map.view
    buttons[214].set_active(True)
    assert shown.map.level == 214
    shown.map.set_level(216)
    assert buttons[216].get_active()
    assert not buttons[214].get_active()
    assert shown.map.view == before
    switcher(shown.window).mark({214}, "has places shown")
    assert buttons[214].has_css_class("semita-marked")
    assert buttons[214].get_tooltip_text() == "Level 1, has places shown"
    switcher(shown.window).mark(())
    assert not buttons[214].has_css_class("semita-marked")
    assert buttons[214].get_tooltip_text() == "Level 1"
    shown.map.set_level(419)  # a landing, not a main level
    assert shown.map.level == 216
    until(lambda: buttons[2].get_width())
    assert all(b.get_width() >= 44 and b.get_height() >= 44 for b in buttons.values())


def test_centre_on_and_fit(shown):
    shown.map.set_insets(bottom=200)
    shown.map.centre_on(400, 250, 215, zoom=3)
    shown.settle()
    view = shown.map.view
    assert (shown.map.level, view.zoom) == (215, 3)
    assert view.to_widget(400, 250) == pytest.approx((view.width / 2, view.height / 2 - 100))
    shown.map.fit((300, 200, 400, 300), 2)
    shown.settle()
    left, bottom, right, top = shown.map.view.area
    assert left < 300 < 400 < right
    assert bottom < 200 < 300 < top


def test_reveal_moves_only_as_far_as_needed(shown):
    shown.map.centre_on(400, 250, zoom=3)
    shown.settle()
    before = shown.map.view
    shown.map.reveal(405, 255)
    assert shown.map.motion._animation is None
    shown.map.set_insets(bottom=100)
    x, y = before.to_map(200, before.height - 10)
    shown.map.reveal(x, y)
    shown.settle()
    assert shown.map.view.to_widget(x, y) == pytest.approx((200, before.height - 124))


def test_centre_on_before_the_map_is_shown(app):
    window = Window(app)
    view = demo_map.map_view()
    view.centre_on(400, 250, zoom=4)
    window.show_map(view)
    window.present()
    until(lambda: view.view.width)
    assert (view.view.x, view.view.y, view.view.zoom) == (400, 250, 4)
    window.destroy()


def test_tap_and_long_press_report_the_place(shown):
    seen = []
    shown.map.connect("tapped", lambda _m, *place: seen.append(place))
    shown.map.connect("long-pressed", lambda _m, *place: seen.append(place))
    x, y = shown.map.view.to_widget(400, 250)
    shown.map.tapped_at(x, y)
    shown.map.pressed_long_at(x, y)
    assert seen == [pytest.approx((400, 250, 2))] * 2


def test_a_tap_on_a_link_opens_its_level(shown):
    demo_map.fill(shown.map)
    shown.map.tapped_at(*shown.map.view.to_widget(564.79, 285.01))
    assert shown.map.level == 215


def test_a_double_tap_zooms_instead_of_tapping(shown):
    seen = []
    shown.map.connect("tapped", lambda *_: seen.append(1))
    zoom = shown.map.view.zoom
    place = shown.map.view.to_map(200, 330)
    for presses in (1, 2):
        shown.map._gestures._pressed(None, presses, 200, 330)
        shown.map._gestures._released(None, presses, 200, 330)
    shown.settle()
    assert shown.map.view.zoom == pytest.approx(zoom + 1)
    assert shown.map.view.to_map(200, 330) == pytest.approx(place)
    assert not seen


class Finger:
    """Stands in for a gesture that started at 200, 330."""

    def get_start_point(self):
        return SimpleNamespace(x=200, y=330)

    def get_current_event_time(self):
        return 0

    def get_bounding_box_center(self):
        return True, 200, 330


@pytest.mark.parametrize("move", [(3, 0), (0, -60)])
def test_a_drag_is_no_tap(shown, move):
    gestures = shown.map._gestures
    gestures._pressed(None, 1, 200, 330)
    gestures._drag_update(Finger(), *move)
    gestures._released(None, 1, 200, 330)
    # A finger trembles by a few pixels.
    assert bool(gestures._tap) == (move == (3, 0))


def test_a_pinch_is_no_tap(shown):
    gestures = shown.map._gestures
    gestures._pressed(None, 1, 200, 330)
    gestures._pinch_begin(Finger(), None)
    gestures._released(None, 1, 200, 330)
    assert not gestures._tap


@pytest.mark.parametrize("present", [True, False])
def test_a_removed_map_is_freed(app, present):
    """The widget is watched, not its Python object (phosh-toolkit
    docs/closed-pages.md)."""
    window = Window(app)

    def used():
        view = demo_map.map_view()
        demo_map.fill(view)
        window.show_map(view)
        if present:
            window.present()
            until(lambda: view.view.width)
            view.centre_on(400, 250, 215, zoom=3)
            view._gestures._pressed(None, 1, 200, 330)
            view._gestures._released(None, 1, 200, 330)
        return view.weak_ref()

    freed = used()
    window.show_map(demo_map.map_view())

    def gone():
        gc.collect()
        return freed() is None

    until(gone)
    window.destroy()


def test_pinch_keeps_the_place_and_stops_at_the_limit(shown):
    shown.map.centre_on(430, 250, zoom=2)
    shown.settle()
    x, y = shown.map.view.to_map(90, 200)
    shown.map.pinched(x, y, 2, 2, 100, 210)
    assert shown.map.view.zoom == 3
    assert shown.map.view.to_map(100, 210) == pytest.approx((x, y))
    shown.map.pinched(x, y, 2, 1000, 100, 210)
    assert shown.map.view.zoom == 6
    assert shown.map.view.to_map(100, 210) == pytest.approx((x, y))


def test_the_first_view_fits_also_after_a_resize(shown):
    shown.window.set_default_size(700, 500)
    until(lambda: shown.map.view.width > 500)
    view = shown.map.view
    assert view.zoom == pytest.approx(view.fitting((98, 126, 765, 420)).zoom)


def test_a_resize_keeps_the_middle(shown):
    shown.map.centre_on(430, 250, zoom=3)
    shown.settle()
    shown.window.set_default_size(700, 500)
    until(lambda: shown.map.view.width > 500)
    assert (shown.map.view.x, shown.map.view.y) == (430, 250)


def test_position_colours_come_from_the_style(shown):
    shown.map.set_position(Position(2, 400, 250, 30))
    until(shown.loaded)
    accent = shown.map._swatches[0].get_color()
    assert (round(accent.red * 255), round(accent.green * 255)) == (0xA8, 0x24)


def test_speed_of_a_drag():
    assert speed([(0, 0, 0), (50, 10, -20)], 60) == (200, -400)
    assert speed([(0, 0, 0), (50, 10, -20)], 500) == (0, 0)
    assert speed([], 5) == (0, 0)


def test_a_tile_that_fails_is_replaced_by_a_coarser_one(app):
    """Without network the map is only stored down to a middle zoom."""

    def fetch(url, _renew):
        if int(url.split("/")[-4]) > 1:
            raise OSError("offline")
        return tile_reply(url)

    map_view = demo_map.map_view(fetch=fetch)
    window = Window(app)
    window.show_map(map_view)
    window.present()
    until(lambda: map_view.view.width)
    map_view.centre_on(400, 300, zoom=4)
    loader = map_view._loader
    until(lambda: any(tile.zoom == 1 and loader.get(tile) for tile in loader._wanted))
    window.destroy()


def test_only_following_does_not_count_as_moved(shown):
    moved = []
    shown.map.connect("moved", lambda *_: moved.append(True))
    shown.map.follow(300, 200, shown.map.levels[1].id)
    shown.settle()
    shown.map.motion.zoom_by(shown.map.view, 1, 10, 10)
    shown.settle()
    assert not moved
    shown.map.centre_on(310, 200)
    shown.map.fit((300, 200, 320, 220))
    shown.map.set_level(shown.map.levels[0].id)
    assert len(moved) == 3
