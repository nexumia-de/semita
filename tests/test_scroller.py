"""How GTK's scroller treats a finger: when it has a direction, and how fast
the list glides on after it."""

import gi
import pytest

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from semita.ui.scroller import _Glide, leave_sideways, speed  # noqa: E402

TAPS = Gtk.EventSequenceState.NONE
SCROLLS = Gtk.EventSequenceState.CLAIMED
SIDEWAYS = Gtk.EventSequenceState.DENIED


@pytest.mark.parametrize(
    ("moves", "result"),
    [
        ([(0, 0, 0), (100, 10, -50)], [100, -500]),
        # From the last one that is older than 150 ms.
        ([(0, 0, 0), (100, 0, 100), (400, 0, 110), (500, 0, 120)], [0, 50]),
        ([(0, 0, 0), (50, 0, 100), (400, 0, 100)], [0, 0]),  # it rested
        ([(7, 1, 2)], [0, 0]),
        ([(7, 1, 2), (7, 1, 9)], [0, 0]),
    ],
)
def test_the_speed_of_a_finger(moves, result):
    assert speed(moves) == result


class Gesture:
    """As much of a Gtk.GestureSwipe as is used here."""

    def __init__(self):
        self._handlers = {}
        self.swipes = []
        _Glide(self)

    def finger(self, state, *events):
        """Goes down and moves; the last of `events` (ms, y) is its going up."""
        self._state = state
        self.emit("begin", self)
        for self._time, self._y in events[:-1]:
            self.emit("update", self)
        self._time, self._y = events[-1]
        self._stopped = None
        self.emit("end", self)
        assert self._stopped == "end"  # GTK's own does nothing

    def connect(self, signal, handler):
        self._handlers[signal] = handler

    def emit(self, signal, *values):
        if signal == "swipe":
            self.swipes.append(values)
        else:
            self._handlers[signal](self, *values)

    def stop_emission_by_name(self, signal):
        self._stopped = signal

    def get_sequence_state(self, _finger):
        return self._state

    def get_point(self, _finger):
        return True, 0, self._y

    def get_current_event_time(self):
        return self._time


def test_each_finger_has_a_speed_of_its_own():
    """The next one after a swipe: GTK would measure it from there."""
    gesture = Gesture()
    gesture.finger(SIDEWAYS, (0, 500), (10, 500))
    gesture.finger(SCROLLS, (900, 300), (950, 200), (950, 200))
    gesture.finger(SIDEWAYS, (2000, 500), (2010, 500))
    gesture.finger(TAPS, (2400, 100), (2410, 104))
    assert gesture.swipes == [(0, 0), (0, -2000), (0, 0), (0, 0)]


def test_a_finger_that_rested_does_not_let_the_list_glide():
    gesture = Gesture()
    gesture.finger(SCROLLS, (900, 300), (950, 200), (1200, 200))
    assert gesture.swipes == [(0, 0)]


@pytest.fixture
def scrolled(app):
    scrolled = Gtk.ScrolledWindow()
    leave_sideways(scrolled)
    return scrolled


def gesture_of(scrolled, kind):
    return next(c for c in scrolled.observe_controllers() if isinstance(c, kind))


def test_a_direction_needs_some_pixels(scrolled):
    pan = gesture_of(scrolled, Gtk.GesturePan)
    heard = []
    pan.connect("drag-update", lambda _pan, *way: heard.append(way))
    for way in ((0, -1), (-5, 5), (0, 6), (-6, 0), (-60, 3)):
        pan.emit("drag-update", *way)
    assert heard == [(0, 6), (-6, 0), (-60, 3)]


def test_the_scroller_hears_of_each_end_once(scrolled):
    """So that a list that was pulled beyond its end comes back."""
    glide = gesture_of(scrolled, Gtk.GestureSwipe)
    heard = []
    glide.connect("swipe", lambda _glide, *velocity: heard.append(velocity))
    glide.connect("end", lambda *_: heard.append("end"))
    glide.emit("end", None)
    assert heard == [(0, 0)]
