"""The schedule as a timeline: the events of one day in the order of their
start, of the whole event or of one place."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402
from phosh_toolkit import widgets as toolkit  # noqa: E402

from semita.schedule import current_day, current_event  # noqa: E402
from semita.ui import texts, times  # noqa: E402
from semita.ui.event_list import EventList  # noqa: E402
from semita.ui.event_row import EventRow  # noqa: E402
from semita.ui.swipe import LeftSwipe  # noqa: E402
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
        self._list = EventList()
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
        self._scrolled = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            vexpand=True,
            child=Adw.Clamp(
                child=self._states,
                maximum_size=CONTENT_WIDTH,
                margin_top=12,
                margin_bottom=12,
                margin_start=12,
                margin_end=12,
            ),
        )
        LeftSwipe(self._list, self._scrolled)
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
        return self._list.rows

    def show_favourite(self, event, favourite):
        """`event` became a favourite or is none any more. The rows stay the
        same, and with them the place of the list."""
        for row in self.rows:
            if row.event.id == event.id:
                row.star.show_favourite(favourite)

    # Days

    def _events(self, day):
        events = self._agenda.schedule.of_day(day)
        if self.place is None:
            return events
        here = self._agenda.rooms_at(self.place)
        return [event for event in events if event.room in here]

    def _first_day(self, now):
        listed = [(day, self._events(day)) for day in self._days]
        return current_day(listed, now) or self._agenda.schedule.day_at(now)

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
        """Fill the list for `day`; one that is on starts at the current time."""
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
        again = self._shown is not None and self._shown[1] == day
        self._shown = shown
        current = current_event(events, now) if events and day.holds(now) else None
        favourites = self._agenda.favourites
        rows = [self._row(event, now, event.id in favourites) for event in events]
        self._list.fill(rows, current, again)
        self._states.set_visible_child_name("events" if events else "nothing")

    def _row(self, event, now, favourite):
        place = self._agenda.place_of(event)
        if place is not None and self.place is not None and place.id == self.place.id:
            place = None  # the user comes from there
        agenda = self._agenda
        return EventRow(event, now, favourite, agenda.toggle_favourite, place, agenda.show_place)
