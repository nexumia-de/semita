"""The schedule as a timeline: the events of one day in the order of their
start, of the whole event or of one place."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402
from phosh_toolkit import widgets as toolkit  # noqa: E402

from semita.ui import texts, times  # noqa: E402
from semita.ui.event_row import EventRow  # noqa: E402
from semita.ui.widgets import CONTENT_WIDTH, bar  # noqa: E402

# More days than this get a list to choose from instead of buttons.
BUTTONS = 5


class SchedulePage(Adw.NavigationPage):
    """`agenda` is the window's Agenda. `place`: only what happens there."""

    def __init__(self, agenda, place=None):
        super().__init__(title="Schedule")
        self.place = place
        self._agenda = agenda
        self._days = ()
        self._day = None  # the chosen Day
        self._shown = None  # what the list was filled from
        self._buttons = self._drop = None
        self._list = Gtk.ListBox(
            selection_mode=Gtk.SelectionMode.NONE,
            valign=Gtk.Align.START,
            css_classes=["boxed-list"],
        )
        self._list.connect("row-activated", lambda _list, row: agenda.show_event(row.event))
        self._problem = Adw.StatusPage(icon_name="network-error-symbolic", title="No Schedule")
        again = Gtk.Button(label="Try Again", halign=Gtk.Align.CENTER)
        again.set_css_classes(["pill", "suggested-action"])
        again.connect("clicked", lambda *_: agenda.retry())
        self._problem.set_child(again)
        # States of one page, without a way back between them.
        self._states = Gtk.Stack(vhomogeneous=False)
        self._states.add_named(toolkit.loading_page(), "loading")
        self._states.add_named(self._list, "events")
        self._states.add_named(self._problem, "problem")
        self._states.add_named(
            Adw.StatusPage(
                icon_name="semita-schedule-symbolic",
                title="Nothing Scheduled",
                description="No events here on this day" if place else "No events on this day",
            ),
            "nothing",
        )
        self._content = Adw.Clamp(
            child=self._states,
            maximum_size=CONTENT_WIDTH,
            margin_top=12,
            margin_bottom=12,
            margin_start=12,
            margin_end=12,
        )
        self._scrolled = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, child=self._content
        )
        self._chooser = Adw.Bin()
        self._bottom = bar(self._chooser)
        title = Adw.WindowTitle(title="Schedule", subtitle=place.title if place else "")
        view = Adw.ToolbarView(content=self._scrolled, bottom_bar_style=Adw.ToolbarStyle.RAISED)
        view.add_top_bar(Adw.HeaderBar(title_widget=title))
        view.add_bottom_bar(self._bottom)
        self.set_child(view)
        self.refresh()

    def refresh(self):
        """The schedule arrived, changed or failed."""
        agenda = self._agenda
        schedule = agenda.schedule
        self._bottom.set_visible(schedule is not None)
        if schedule is None:
            self._problem.set_description(texts.problem(agenda.error) if agenda.error else "")
            self._states.set_visible_child_name("problem" if agenda.error else "loading")
            return
        if schedule.days != self._days:
            self._days = schedule.days
            self._chooser.set_child(self._make_chooser())
        now = agenda.now()
        wanted = self._day if self._day in self._days else self._first_day(now)
        self._show(wanted, now)

    @property
    def rows(self):
        """The EventRows shown."""
        rows, row = [], self._list.get_first_child()
        while row is not None:
            rows.append(row)
            row = row.get_next_sibling()
        return rows

    # Days

    def _events(self, day):
        events = self._agenda.schedule.of_day(day)
        if self.place is None:
            return events
        here = self._agenda.rooms_at(self.place)
        return [event for event in events if event.room in here]

    def _first_day(self, now):
        """Today if something is still to come, else the next day with
        events, else the last one with some."""
        with_events = [day for day in self._days if self._events(day)]
        for day in with_events:
            if any(event.end > now for event in self._events(day)):
                return day
        return with_events[-1] if with_events else self._agenda.schedule.day_at(now)

    def _make_chooser(self):
        names = [times.day_name(day.start) for day in self._days]
        if len(names) > BUTTONS:
            self._buttons = None
            self._drop = Gtk.DropDown.new_from_strings(names)
            self._drop.set_tooltip_text("Day")
            self._drop.connect("notify::selected", self._day_picked)
            return self._drop
        box = Gtk.Box(homogeneous=True, css_classes=["linked"])
        self._buttons = []
        for name, day in zip(names, self._days, strict=True):
            button = Gtk.ToggleButton(label=name, group=self._buttons[0] if self._buttons else None)
            button.connect("toggled", self._day_toggled, day)
            self._buttons.append(button)
            box.append(button)
        return box

    def _day_toggled(self, button, day):
        if button.get_active() and day != self._day:
            self._show(day, self._agenda.now())

    def _day_picked(self, drop, _property):
        day = self._days[drop.get_selected()]
        if day != self._day:
            self._show(day, self._agenda.now())

    def _show(self, day, now):
        """Fill the list for `day`; a day that is on starts at what runs."""
        self._day = day
        if day is None:
            self._states.set_visible_child_name("nothing")
            return
        number = self._days.index(day)
        if self._buttons is None:
            self._drop.set_selected(number)
        else:
            self._buttons[number].set_active(True)
        events = self._events(day)
        running = [event.id for event in events if event.runs_at(now)]
        shown = (self._agenda.schedule, day, running, self._agenda.places_version)
        if shown == self._shown:
            return
        moved = self._shown is None or self._shown[1] != day
        self._shown = shown
        self._list.remove_all()
        first = None
        for event in events:
            place = self._agenda.place_of(event)
            if place is not None and self.place is not None and place.id == self.place.id:
                place = None  # the user comes from there
            row = EventRow(event, now, place, self._agenda.show_place)
            if first is None and event.end > now:
                first = row
            self._list.append(row)
        self._states.set_visible_child_name("events" if events else "nothing")
        if moved:
            self._scroll_to(first if events and day.holds(now) else None)

    def _scroll_to(self, row):
        """`row` at the upper edge, the top for None. Once the list has
        its size."""
        frames = [0]

        def tick(*_):
            frames[0] += 1
            if frames[0] < 2:
                return True
            top = 0
            if row is not None and row.get_parent() is not None:
                found, bounds = row.compute_bounds(self._content)
                top = bounds.get_y() if found else 0
            self._scrolled.get_vadjustment().set_value(top)
            return False

        self.add_tick_callback(tick)
