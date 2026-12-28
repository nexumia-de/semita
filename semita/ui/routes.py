"""The route: its ends, asking the server, and walking along its steps."""

from functools import partial

from phosh_toolkit import closing, tasks

from semita.api import NotFound, Offline, Refused
from semita.api.route import NoRoute
from semita.map import ORIGIN, Marker
from semita.ui import texts
from semita.ui.plan_page import PlanPage
from semita.ui.route_choices import RouteChoices
from semita.ui.steps_page import StepsPage
from semita.venue.itinerary import Itinerary

TITLES = {"origin": "Choose Start", "destination": "Choose Destination"}


class Routes:
    """`window` as for places.Places, with `search()` and `navigation`."""

    def __init__(self, window):
        self._window = window
        self.origin = self.destination = None
        self.itinerary = None
        self.step = 0
        self.problem = ""
        self.can_retry = False
        self._asked = None
        self._plan = None  # the open PlanPage
        self.choices = RouteChoices(window, self._update)
        self._mine = None  # the end that is the user's position
        self._then_steps = False  # open the steps with the answer
        self._undo = None  # the toast that brings an ended route back

    # What the plan page shows

    @property
    def complete(self):
        return self.origin is not None and self.destination is not None

    @property
    def busy(self):
        return self._asked is not None

    def _update(self):
        if self._plan is not None and not closing.closed(self._plan):
            self._plan.update()

    # The ends

    def set_end(self, end, place):
        """`end` is "origin" or "destination". A route within one place
        makes no sense: the other end is emptied then."""
        other = "destination" if end == "origin" else "origin"
        setattr(self, end, place)
        at_other = getattr(self, other)
        if at_other and (at_other.id == place.id or place.id in at_other.members):
            setattr(self, other, None)
        self._forget_answer()

    @property
    def _position(self):
        return self._window.positioning.place

    def start_here(self):
        """The user's position as the start."""
        self._mine = self._position
        self.set_end("origin", self._mine)

    def _refresh_position(self):
        """The user may have walked on since it was chosen."""
        now = self._position
        for end in TITLES:
            if now and self._mine and getattr(self, end) is self._mine:
                setattr(self, end, now)
                self._mine = now
                break

    def swap(self):
        self.origin, self.destination = self.destination, self.origin
        self._forget_answer()

    def _forget_answer(self):
        self._asked = None
        self.problem = ""
        self._update()

    def use_place(self, end):
        """The chosen place as an end; then ask for what is missing."""
        place = self._window.places.place
        if place is None:
            return
        self.set_end(end, place)
        if end == "destination" and self.origin is None and self._position:
            self.start_here()
        self.open_plan()
        if self.complete:
            self.find()
        else:
            self.pick("destination" if end == "origin" else "origin")

    # Pages

    def open_plan(self, *_):
        navigation = self._window.navigation
        navigation.pop_to_tag("map")
        self.problem = ""
        self._plan = PlanPage(self, self.pick, self.edit_options)
        self._plan.connect("hidden", self._plan_hidden)
        navigation.push(self._plan)

    def _plan_hidden(self, page):
        """Closed, not only covered by a picker. An answer that is still to
        come is not wanted any more, and ends without a route are not those
        of the next one. A single end stays: the other one may be on the
        map."""
        if page is not self._plan or page in list(self._window.navigation.get_navigation_stack()):
            return
        self._asked = self._plan = None
        if self.itinerary is not None:
            route = self.itinerary.route
            self.origin, self.destination = route.origin, route.destination
        elif self.complete:
            self.origin = self.destination = None

    def pick(self, end):
        self._forget_answer()
        # Only as the start: nobody asks for the way to where they are.
        mine = self._position if end == "origin" else None
        self._window.search(TITLES[end], partial(self._picked, end, mine), position=mine)

    def _picked(self, end, mine, place):
        """The last missing end starts the search for the route; a changed
        one does not, more changes may follow."""
        was_complete = self.complete
        self._window.state.used(place)
        self.set_end(end, place)
        if place is mine:
            self._mine = place
        self._window.navigation.pop()
        if self.complete and not was_complete:
            self.find()

    def edit_options(self):
        def push(page):
            navigation = self._window.navigation
            if self._plan is not None and navigation.get_visible_page() is self._plan:
                navigation.push(page)

        self.choices.make_page(push)

    def show_steps_soon(self):
        """With the answer, if the server is still being asked."""
        self._then_steps = self.busy
        if not self.busy:
            self.show_steps()

    def show_steps(self, *_):
        if self.itinerary is None:
            return
        window = self._window
        window.navigation.push(
            StepsPage(self.itinerary, window.venue, self.step, self._step_chosen)
        )

    def _step_chosen(self, number):
        self._window.navigation.pop_to_tag("map")
        self.go_to(number)

    # Asking

    def ask(self, origin, destination):
        """The route between two places, as if both had been picked."""
        self.set_end("origin", origin)
        self.set_end("destination", destination)
        self.open_plan()
        self.find()

    def find(self, *_):
        """Ask the server for the route between the ends."""
        if not self.complete or self.busy:
            return
        self._refresh_position()
        self._asked = asked = object()
        self._then_steps = False
        self.problem = ""
        options = self._window.state.options
        tasks.run(
            self._window.client.route,
            partial(self._answered, asked, options),
            self.origin,
            self.destination,
            options,
        )
        self._update()

    def _answered(self, asked, options, answer, error):
        if asked is not self._asked:
            return
        self._asked = None
        self.can_retry = False
        if error is not None:
            self._failed(error, options)
        elif isinstance(answer, NoRoute):
            self.problem = answer.message.rstrip(".")
        else:
            self._window.state.form = answer.form
            self._show(Itinerary(answer, self._window.venue))
            if self._then_steps:
                self.show_steps()
        self._update()

    def _failed(self, error, options):
        self.can_retry = True
        if isinstance(error, NotFound):
            self.problem = "The map server does not know the start or destination any more"
            self.can_retry = False
        elif isinstance(error, Refused) and options is not None:
            # The event changed its options; keeping them would fail for ever.
            self._window.state.options = None
            self.problem = "The server no longer takes these route options, the defaults are set"
        elif isinstance(error, Offline):
            self.problem = "Routes need a connection to the map server"
        else:
            self.problem = texts.problem(error)

    # On the map

    @property
    def markers(self):
        """Where the current step starts, and the goal."""
        if self.itinerary is None:
            return []
        start, *goal = self.itinerary.markers or [None]
        if self.step:
            step = self.itinerary.steps[self.step]
            start = Marker(step.level, *step.points[0], ORIGIN)
        return [marker for marker in (start, *goal) if marker]

    def _show(self, itinerary):
        window = self._window
        self.itinerary = itinerary
        self.step = 0
        window.places.close()
        window.map.set_route(itinerary.lines)
        window.map_page.route_card.show_route(itinerary)
        self._update_step()
        window.update_bar()
        window.navigation.pop_to_tag("map")
        if itinerary.start:
            level, bounds = itinerary.start
            window.map_page.when_laid_out(lambda: window.map.fit(bounds, level))

    def end(self, *_):
        """Clear the route; the toast brings it back."""
        old = self.itinerary, self.step, self.origin, self.destination
        if old[0] is None:
            return
        self.clear()

        client = self._window.client

        def undo():
            if client is not self._window.client:  # pressed while it left
                return
            itinerary, step, self.origin, self.destination = old
            self._show(itinerary)
            if step:
                self.step = step
                self._update_step()
                self._window.map_page.when_laid_out(partial(self.go_to, step))

        self._undo = self._window.toast("Route ended", "Undo", undo)

    def reset(self):
        """Another server: its options, places and map are others."""
        if self._undo is not None:
            self._undo.dismiss()
        self._undo = self._plan = self._mine = None
        self.choices.clear()
        self.problem = ""
        self.can_retry = False
        self.clear()

    def clear(self):
        self.itinerary = self.origin = self.destination = self._asked = None
        self.step = 0
        if self._window.map:
            self._window.map.set_route(())
            self._window.update_markers()
        self._window.update_bar()

    def go_to(self, number):
        """Show a step on the map, on its level."""
        if self.itinerary is None or not 0 <= number < len(self.itinerary.steps):
            return
        self.step = number
        self._update_step()
        step = self.itinerary.steps[number]
        self._window.map.fit(step.bounds, step.level)

    def _update_step(self):
        steps = self.itinerary.steps
        if steps:
            self._window.map_page.route_card.show_step(self.itinerary, self.step)
        self._window.update_markers()
        self._window.enable("previous-step", self.step > 0)
        self._window.enable("next-step", self.step < len(steps) - 1)

    def copy_link(self, *_):
        if self.itinerary is not None:
            route = self.itinerary.route
            self._window.copy(self._window.venue.route_link(route.origin, route.destination))
