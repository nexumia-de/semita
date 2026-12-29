"""The event's schedule in the window: loading it, which place an event is
at, the favourites, what the card of a place says, and the pages."""

import logging
from datetime import UTC
from functools import partial

from semita import development
from semita.api import follow
from semita.schedule import match, parse
from semita.ui import times
from semita.ui.event_page import EventPage
from semita.ui.schedule_page import SchedulePage

log = logging.getLogger(__name__)


class Agenda:
    """`window` has `client`, `venue`, `state`, `places`, `navigation`,
    `map_page` and `open_link()`. `schedule` is None until it has arrived,
    `error` why the last look at it failed."""

    def __init__(self, window):
        self._window = window
        self._address = None
        self._loading = False
        self.schedule = None
        self.error = None
        self.places_version = 0  # grows when rooms may be other places
        self._places = {}  # room name → place

    @property
    def available(self):
        """Whether this server's event has a schedule the app knows of."""
        return self._address is not None

    def open(self, client):
        """Another server: nothing of the old schedule stays."""
        self._address = development.schedule_address(client.server)
        self._loading = False
        self.schedule = self.error = None
        self._places = {}
        self.places_version += 1
        self._window.map_page.schedule_button.set_visible(self._address is not None)
        self._window.enable("schedule", False)
        self.update_card()

    def load(self):
        """Read the schedule, or ask whether it changed. One at a time."""
        if self._address is None or self._loading:
            return
        self._loading = True
        client = self._window.client
        call = partial(client.document, self._address, parse)
        follow(call, partial(self._arrived, client))

    def retry(self):
        self.error = None
        self._refresh()
        self.load()

    def _arrived(self, client, schedule, error, final):
        if client is not self._window.client:
            return
        if final:
            self._loading = False
            self.error = error
            if error is not None:
                log.debug("no schedule: %s", error)
        if schedule is not None and schedule is not self.schedule:
            self.schedule = schedule
            self._match()
        self._refresh()

    def venue_changed(self):
        """The places are new objects."""
        self._match()
        self._refresh()

    def _match(self):
        venue = self._window.venue
        if self.schedule is not None and venue is not None:
            self._places = match(self.schedule, venue.places)
            self.places_version += 1

    def _refresh(self):
        window = self._window
        window.enable("schedule", self._address is not None and window.venue is not None)
        self.update_card()
        for page in window.navigation.get_navigation_stack():
            if isinstance(page, SchedulePage):
                page.refresh()

    # What is where

    def now(self):
        zone = self.schedule.days[0].start.tzinfo if self.schedule and self.schedule.days else UTC
        return development.now(zone)

    def place_of(self, event):
        """The place on the map, or None."""
        return self._places.get(event.room)

    def rooms_at(self, place):
        """Names of the schedule's rooms at `place`; in a space also those
        of the places in it."""
        box = place.bounds if place.type == "space" and place.point else None
        return {
            room
            for room, known in self._places.items()
            if known.id == place.id
            or (
                box
                and known.point.level == place.point.level
                and box.left <= known.point.x <= box.right
                and box.bottom <= known.point.y <= box.top
            )
        }

    def update_card(self):
        """What runs or comes next at the chosen place."""
        place = self._window.places.place
        coming = None
        if place is not None and self.schedule is not None:
            rooms = self.rooms_at(place)
            if rooms:
                events = [event for event in self.schedule.events if event.room in rooms]
                coming = times.coming(events, self.now()) or ("Schedule", None)
        self._window.map_page.place_card.show_coming(coming)

    # Favourites

    @property
    def favourites(self):
        """Ids of the events the user marked."""
        return self._window.state.favourites

    def toggle_favourite(self, event):
        favourite = event.id not in self.favourites
        self._window.state.mark(event, favourite)
        for page in self._window.navigation.get_navigation_stack():
            if isinstance(page, SchedulePage | EventPage):
                page.show_favourite(event, favourite)

    # Pages

    def open_page(self, place=None):
        """The timeline of the event, or of `place`."""
        if self.schedule is None or self.error is not None:
            self.load()
        self._window.navigation.push(SchedulePage(self, place))

    def open_for_place(self, *_):
        if self._window.places.place is not None:
            self.open_page(self._window.places.place)

    def show_event(self, event):
        window = self._window
        page = EventPage(
            event,
            event.id in self.favourites,
            self.toggle_favourite,
            self.place_of(event),
            self.show_place,
            window.open_link,
        )
        window.navigation.push(page)

    def show_place(self, place):
        """From the timeline over to the map."""
        self._window.navigation.pop_to_tag("map")
        self._window.places.choose(place)
