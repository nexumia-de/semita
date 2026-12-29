"""GTK's scroller and a finger that goes sideways: it gets such a finger first
and has to leave it to the rows and the page (docs/favourites.md)."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

# Pixels. A shorter way has no direction. The scroller takes a finger at 8.
CLEAR = 6
# Milliseconds. What a finger did before that does not count for its speed.
RECENT = 150
# What the scroller has made of a finger then.
SCROLLS = Gtk.EventSequenceState.CLAIMED


def leave_sideways(scrolled):
    """Corrects two gestures of `scrolled`, a Gtk.ScrolledWindow of GTK 4.14
    to 4.24."""
    for controller in scrolled.observe_controllers():
        if isinstance(controller, Gtk.GesturePan):
            controller.connect("drag-update", _wait_for_a_direction)
        elif isinstance(controller, Gtk.GestureSwipe):
            _Glide(controller)


def _wait_for_a_direction(pan, dx, dy):
    """Before the gesture that decides whether a finger scrolls. It goes by
    the first movement, and that can be a pixel of jitter: then a swipe
    scrolled, and a finger that should scroll did nothing."""
    if max(abs(dx), abs(dy)) < CLEAR:
        pan.stop_emission_by_name("drag-update")


def speed(moves):
    """(x, y) in pixels per second at the end of `moves`, (ms, x, y) each:
    as GTK has it, from the last one that is not recent."""
    end, *place = moves[-1]
    first = next(i for i, (time, *_) in enumerate(moves) if time >= end - RECENT)
    start, *before = moves[max(0, first - 1)]
    took = end - start
    return [(to - at) * 1000 / took if took else 0 for at, to in zip(before, place, strict=True)]


class _Glide:
    """Tells a scroller how fast its list glides on, in place of the gesture
    `glide`. GTK's keeps the movements of a finger that then went sideways
    and measures the speed of the next one from there: a tap made the list
    glide away. Here each finger has a record of its own."""

    def __init__(self, glide):
        self._moves = []
        glide.connect("begin", self._begin)
        glide.connect("update", self._moved)
        glide.connect("end", self._end)

    def _begin(self, _glide, _finger):
        self._moves = []

    def _moved(self, glide, finger):
        _known, x, y = glide.get_point(finger)
        self._moves.append((glide.get_current_event_time(), x, y))

    def _end(self, glide, finger):
        """Also for a finger that did not scroll: without a speed, a list
        that was pulled beyond its end comes back."""
        glide.stop_emission_by_name("end")
        if finger is not None and glide.get_sequence_state(finger) == SCROLLS:
            self._moved(glide, finger)
            glide.emit("swipe", *speed(self._moves))
        else:
            glide.emit("swipe", 0, 0)
