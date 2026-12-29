"""A row of a list is pulled to the left: when a drag is that, how far the
row goes and whether letting go counts (docs/favourites.md)."""

import math

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from semita.ui.scroller import leave_sideways  # noqa: E402

# Pixels. A drag this long has a direction, as for libadwaita's swipe back.
START = 16
# From there on the row follows the finger; this far, and letting go counts.
ENOUGH = 64


def is_pull(dx, dy):
    """Whether a drag by this much pulls to the left, None while it is too
    short to tell. Twice as far to the side as up or down: GTK's own rule
    for what is no scrolling."""
    if math.hypot(dx, dy) < START:
        return None
    return -dx > 2 * abs(dy)


def distance(dx):
    """How far a pull by `dx` moves the row. It starts where the drag became
    one, so that the row does not jump."""
    return max(0, -dx - START)


def counts(dx):
    """Whether letting go now does something."""
    return distance(dx) >= ENOUGH


class LeftSwipe:
    """On the rows of `rows`, a Gtk.ListBox in the Gtk.ScrolledWindow
    `scrolled`: `row.follow(distance, counts)` with each movement of the
    finger or pointer, at the end `row.let_go(counts)`. To the right in
    right-to-left languages, where the swipe back goes to the left.

    A finger that scrolls never gets this far: GTK's scrolling is asked
    first and takes it away ("cancel")."""

    def __init__(self, rows, scrolled):
        self._row = None  # under the finger, while the drag may be a pull
        self._follows = False  # the drag is one
        self._left = 1  # -1 in a right-to-left language
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._begin)
        drag.connect("drag-update", self._update)
        drag.connect("drag-end", self._end)
        # Something else has the drag now. "drag-end" still comes after it.
        drag.connect("cancel", lambda *_: self._stop(False))
        rows.add_controller(drag)
        leave_sideways(scrolled)

    def _begin(self, drag, _x, y):
        rows = drag.get_widget()
        self._row = rows.get_row_at_y(int(y))
        self._left = -1 if rows.get_direction() == Gtk.TextDirection.RTL else 1

    def _update(self, drag, dx, dy):
        if self._row is None:
            return
        dx *= self._left
        if not self._follows:
            pull = is_pull(dx, dy)
            if pull is None:
                return
            if not pull:
                self._row = None
                drag.set_state(Gtk.EventSequenceState.DENIED)
                return
            self._follows = True
            # No tap on the row or one of its buttons any more.
            drag.set_state(Gtk.EventSequenceState.CLAIMED)
        self._row.follow(distance(dx), counts(dx))

    def _end(self, _drag, dx, _dy):
        self._stop(counts(dx * self._left))

    def _stop(self, done):
        row, follows = self._row, self._follows
        self._row, self._follows = None, False
        if follows:
            row.let_go(done)
