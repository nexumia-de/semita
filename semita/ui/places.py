"""The place the user has chosen: found by a tap or a search, shown on the
map and in the card below it."""

import logging
from dataclasses import replace
from functools import partial

from phosh_toolkit import tasks

from semita.api import follow
from semita.map import Marker
from semita.ui import texts
from semita.ui.details_page import DetailsPage
from semita.venue.venue import AREAS, MOVING

log = logging.getLogger(__name__)

# Pixels a tap may miss the point of a place by.
REACH = 22
# Square metres of a box: a tap into a larger space (a hall, a foyer) means
# the spot, one into a smaller one the room.
ROOM = 3000


class Places:
    """`window` has `client`, `venue`, `state`, `map_page` and `toast()`."""

    def __init__(self, window):
        self._window = window
        self.place = None
        self._asked = None  # the question whose answer still counts

    @property
    def markers(self):
        return self._window.venue.markers(self.place) if self.place else []

    def follow_map(self, map_view):
        map_view.connect("tapped", self._tapped)
        map_view.connect("long-pressed", self._long_pressed)

    # Choosing

    def choose(self, place, *, fly=True):
        """Show `place` on the map and in the card."""
        window = self._window
        self.place = place
        self._asked = asked = object()
        window.state.used(place)
        window.map_page.place_card.show_place(place)
        window.map.set_highlight()
        window.update_bar()
        window.update_markers()
        if place.type in AREAS:
            follow(partial(window.client.geometry, place.id), partial(self._outlined, asked))
        elif place.type == MOVING:
            tasks.run(window.client.moving_place, partial(self._found, asked), place.id)
        window.map_page.when_laid_out(partial(self._fly if fly else self._reveal, asked))

    def close(self):
        self.place = self._asked = None
        if self._window.map:
            self._window.map.set_highlight()
            self._window.update_markers()
        self._window.update_bar()

    def _fly(self, asked):
        if asked is not self._asked:
            return
        window, place = self._window, self.place
        if place.type == "level":
            window.map.set_level(window.venue.main_level(place.id))
        elif area := window.venue.area(place, window.map.level):
            level, bounds = area
            window.map.fit(bounds, level)

    def _reveal(self, asked):
        """A tapped place stays where it is, unless the card took the room
        its pin needs."""
        if asked is self._asked and len(markers := self.markers) == 1:
            pin = markers[0]
            if pin.level == self._window.map.level:
                self._window.map.reveal(pin.x, pin.y)

    def _outlined(self, asked, geometry, _error, _final):
        """Without an outline the marker has to do."""
        if asked is not self._asked or geometry is None or geometry.level is None:
            return
        level = self._window.venue.main_level(geometry.level)
        shape = {"type": geometry.type, "coordinates": geometry.coordinates}
        self._window.map.set_highlight(level, shape)

    def _found(self, asked, found, error):
        """Where the moving place is. Kept in memory only."""
        if asked is not self._asked:
            return
        if error is not None or found is None or found.point is None:
            self._window.toast(texts.problem(error) if error else "Its position is not known now")
            return
        self.place = replace(self.place, point=found.point, subtitle=found.subtitle)
        self._window.map_page.place_card.show_place(self.place)
        self._window.update_markers()
        self._fly(asked)

    # On the map

    def _tapped(self, map_view, x, y, level):
        venue = self._window.venue
        view = map_view.view
        reach = REACH / view.scale
        # A spot of the filter is what the user sees there.
        if place := self._window.filters.place_at(level, x, y, reach) or venue.nearest(
            level, x, y, view.zoom, reach
        ):
            self.choose(place, fly=False)
        else:
            self._ask(level, x, y, exact=False)

    def _long_pressed(self, _map, x, y, level):
        self._ask(level, x, y, exact=True)

    def _ask(self, level, x, y, *, exact):
        """The server knows what is at a point. The pin shows at once that
        the tap was seen."""
        window = self._window
        point_id = window.venue.custom_id(level, x, y)
        if point_id is None:
            return
        self._asked = asked = object()
        window.map.set_markers([*window.routes.markers, Marker(level, x, y)])
        tasks.run(
            window.client.location, partial(self._answered, asked, (level, x, y), exact), point_id
        )

    def _answered(self, asked, at, exact, point, error):
        if asked is not self._asked:
            return
        venue = self._window.venue
        if error is not None:
            log.debug("point not described: %s", error)
            place = None if exact else venue.around(*at)
            self.choose(place or venue.bare_point(*at), fly=False)
            return
        place = None if exact else venue.containing(point)
        if place is not None and place.type == "space" and venue.size(place) > ROOM:
            place = None
        self.choose(place or point, fly=False)

    # Pages

    def show_details(self, *_):
        if self.place is None:
            return
        window = self._window
        window.navigation.push(
            DetailsPage(self.place, window.client, window.venue, self._follow, window.open_link)
        )

    def _follow(self, place):
        """A place named on the details page: over to the map."""
        self._window.navigation.pop_to_tag("map")
        self.choose(place)

    def copy_link(self, *_):
        if self.place is not None:
            self._window.copy(self._window.venue.link(self.place))
