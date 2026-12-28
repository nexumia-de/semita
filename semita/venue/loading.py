"""Collects the server's answers for a venue: copies on disk at once, then
what is new."""

from functools import partial

from phosh_toolkit import tasks

from semita.api import SearchIndex, follow
from semita.venue.venue import Venue

NEEDED = ("settings", "bounds", "levels")


class Loading:
    """`changed(venue)` runs with each new Venue, as soon as there is enough
    for a map. `done(error)` runs once per load(): with an error when
    something is missing, or None; `client.online` then tells whether the
    data is new.
    `cancelled` is for a client that is no longer used."""

    def __init__(self, client, changed, done):
        self.client = client
        self.cancelled = False
        self.running = False
        self._changed = changed
        self._done = done
        self._parts = {}
        self._index = None
        self._indexing = None  # the places the newest index is made of
        self._open = 0
        self._error = None

    def load(self):
        """Read everything, or ask whether it changed. One at a time."""
        if self.running:
            return
        self.running = True
        self._error = None
        calls = {
            "settings": self.client.settings,
            "bounds": self.client.bounds,
            "levels": self.client.levels,
            "places": self.client.locations,
            "searchable": partial(self.client.locations, searchable=True),
        }
        self._open = len(calls)
        for name, call in calls.items():
            follow(call, partial(self._arrived, name))

    def _arrived(self, name, value, error, final):
        if self.cancelled:
            return
        if value is not None and value is not self._parts.get(name):
            new = value != self._parts.get(name)
            self._parts[name] = value
            if new and name == "searchable":
                self._make_index(value)
            elif new:
                self._tell()
        if error is not None and name not in self._parts:
            self._error = self._error or error
        if final:
            self._open -= 1
            if not self._open:
                self.running = False
                if self._index is None and "searchable" not in self._parts:
                    # Better the wrong order than no search.
                    places = self._parts.get("places")
                    if places:
                        self._make_index(places)
                self._done(self._error)

    def _make_index(self, places):
        """A thousand places take a moment: not on the main loop."""
        self._indexing = places
        tasks.run(SearchIndex, partial(self._indexed, places), places)

    def _indexed(self, places, index, _error):
        if self.cancelled or places is not self._indexing:
            return
        self._index = index
        self._tell()

    def _tell(self):
        if all(name in self._parts for name in NEEDED) and any(
            level.on_top_of is None for level in self._parts["levels"]
        ):
            self._changed(
                Venue(
                    self.client.server,
                    *(self._parts[name] for name in NEEDED),
                    self._parts.get("places", ()),
                    self._index,
                )
            )
