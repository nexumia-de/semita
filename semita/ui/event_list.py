"""The rows of a timeline, as a list that stands where it should."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402


class EventList(Gtk.ListBox):
    """Of EventRows, somewhere in a Gtk.ScrolledWindow.

    New rows have no size before the next layout. Where the list is to stand
    is kept until then and set right after it, before anything is drawn:
    nobody waits for it or sees it move (docs/schedule.md)."""

    def __init__(self):
        super().__init__(
            selection_mode=Gtk.SelectionMode.NONE,
            valign=Gtk.Align.START,
            css_classes=["boxed-list"],
        )
        # Until the next layout: the row to stand at, None for the top, and
        # its distance from the upper edge.
        self._goal = None
        self._handler = None
        # Not self._watch: that would keep a closed list until Python's
        # cycle collector runs.
        self.connect("map", EventList._watch)
        self.connect("unmap", EventList._unwatch)

    @property
    def rows(self):
        rows, row = [], self.get_first_child()
        while row is not None:
            rows.append(row)
            row = row.get_next_sibling()
        return rows

    def fill(self, rows, event=None, again=False):
        """Show `rows` instead, from the top or with the one of `event` at
        the upper edge. `again`: they are newer data for what is shown. Then
        what the user sees stays where it is."""
        focused = self._focused_row()
        if again and self.get_first_child() is not None:
            goal, distance = self._goal or self._at_edge()
            goal = _same(rows, goal)
            focus = goal if focused is None else _same(rows, focused)
        else:
            # The first one has the page's margin above it: that is the top.
            goal, distance = next((row for row in rows[1:] if row.event is event), None), 0
            focus = goal
        self.remove_all()
        for row in rows:
            self.append(row)
        # The keyboard focus stays with its event, and comes in where the
        # list stands. GTK would take the first row and scroll there.
        self.set_focus_child(focus)
        if focused is not None and rows:
            (focus or rows[0]).grab_focus()
        self._goal = goal, distance

    def _focused_row(self):
        """The one with the window's focus, or None. Not from FOCUS_WITHIN
        or the focus child: GTK takes both away while another window is
        active."""
        root = self.get_root()
        focus = root.get_focus() if root is not None else None
        if focus is None or not focus.is_ancestor(self):
            return None
        return focus.get_ancestor(Gtk.ListBoxRow)

    def _at_edge(self):
        """The row at the upper edge and its distance from it. None at the
        top: there the list stays, also when an earlier event is added."""
        scrolled = self.get_ancestor(Gtk.ScrolledWindow)
        if not scrolled.get_vadjustment().get_value():
            return None, 0
        row = self.get_row_at_y(max(0, int(-_top(self, scrolled))))
        return row, _top(row, scrolled)

    def _watch(self):
        """GTK lays out in this signal of the frame clock, and again before
        it draws if a handler asks for it."""
        self._handler = self.get_frame_clock().connect_after("layout", self._laid_out)

    def _unwatch(self):
        self.get_frame_clock().disconnect(self._handler)

    def _laid_out(self, _clock):
        if self._goal is None:
            return
        row, distance = self._goal
        if row is not None and not row.get_height():
            return  # put off: X11 is still changing the size of the window
        self._goal = None
        scrolled = self.get_ancestor(Gtk.ScrolledWindow)
        place = scrolled.get_vadjustment()
        # Laid out at whole pixels, also while a new focus starts to scroll,
        # which set_value() ends.
        now = int(place.get_value())
        place.set_value(0 if row is None else now + _top(row, scrolled) - distance)


def _top(widget, scrolled):
    """How far `widget` begins below the upper edge of what is visible."""
    _found, bounds = widget.compute_bounds(scrolled)
    return bounds.get_y()


def _same(rows, old):
    """The one of the new `rows` for `old`: its event, or the one nearest in
    time if that is gone or was moved. None for None."""
    if old is None:
        return None

    def difference(row):
        return abs(row.event.start - old.event.start), row.event.id != old.event.id

    return min(rows, key=difference, default=None)
