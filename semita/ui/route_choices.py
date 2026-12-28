"""How routes are found: what the user chose for this server, and the page
to change it, for the route page and the preferences."""

import logging

from phosh_toolkit import tasks

from semita.api.route import RouteOptions
from semita.ui.options_page import OptionsPage

log = logging.getLogger(__name__)


class RouteChoices:
    """`window` has `client` and `state`; `changed()` runs after a change."""

    def __init__(self, window, changed):
        self._window = window
        self._changed = changed
        self._defaults = None  # the server's RouteOptions

    def clear(self):
        """Another server."""
        self._defaults = None

    @property
    def available(self):
        """The server sends the choices with a route."""
        return bool(self._window.state.form)

    @property
    def text(self):
        if not self.available:
            return "Available after the first route"
        return "Default" if self._window.state.options is None else "Changed"

    def make_page(self, ready):
        """`ready(page)` once the server's defaults are known."""
        client, state = self._window.client, self._window.state

        def changed(options):
            state.options = options
            self._changed()

        def show(defaults, error):
            if client is not self._window.client:
                return
            if error is not None:
                log.debug("no default options: %s", error)
            self._defaults = defaults or self._defaults or RouteOptions()
            ready(OptionsPage(state.form, self._defaults, state.options, changed))

        if self._defaults is not None:
            show(self._defaults, None)
        else:
            tasks.run(client.route_options, show)
