"""What the app remembers per server between two starts."""

import logging
from dataclasses import dataclass, field

from phosh_toolkit.settings import JsonStore, app_dir

from semita.api import address
from semita.api.route import OptionField, RouteOptions

log = logging.getLogger(__name__)

RECENT = 8


@dataclass
class State:
    """The fields are plain JSON. Points on the map and moving places are
    never kept: they can be where a person is."""

    level: int | None = None
    view: list | None = None  # x, y, zoom
    recent: list = field(default_factory=list)  # ids, the last one first
    options: dict | None = None  # RouteOptions the user chose
    form: list = field(default_factory=list)  # OptionFields as lists
    locating: bool = False  # the user agreed to send Wi-Fi scans to this server


class StateFile:
    """The State of one server on disk. Damaged content counts as none."""

    def __init__(self, server):
        path = app_dir("data", "semita") / address.folder(server) / "state.json"
        self._store = JsonStore(path, State)
        try:
            self.state = self._store.load()
        except OSError as error:
            log.warning("cannot read the state: %s", error)
            self.state = State()

    def save(self):
        try:
            self._store.save(self.state)
        except OSError as error:
            log.warning("cannot save the state: %s", error)

    @property
    def view(self):
        """(level, x, y, zoom) or None."""
        try:
            x, y, zoom = map(float, self.state.view)
            return int(self.state.level), x, y, zoom
        except (TypeError, ValueError):
            return None

    @view.setter
    def view(self, value):
        self.state.level, *self.state.view = value

    @property
    def recent(self):
        kept = self.state.recent
        return [i for i in kept if isinstance(i, int)] if isinstance(kept, list) else []

    def used(self, place):
        """`place` was chosen."""
        if isinstance(place.id, int) and place.type != "dynamiclocation":
            others = [known for known in self.recent if known != place.id]
            self.state.recent = [place.id, *others][:RECENT]
            self.save()

    @property
    def options(self):
        """RouteOptions the user chose, or None for the server's."""
        try:
            return RouteOptions.parse(self.state.options) if self.state.options else None
        except (AttributeError, TypeError):
            return None

    @options.setter
    def options(self, value):
        self.state.options = None if value is None else value.to_json()
        self.save()

    @property
    def locating(self):
        """Whether the user's position may be asked for: only their own
        yes for this server counts."""
        return self.state.locating is True

    @locating.setter
    def locating(self, value):
        self.state.locating = value
        self.save()

    @property
    def form(self):
        """The OptionFields of the last route, for the options page."""
        try:
            return tuple(
                OptionField(name, label, tuple((key, title) for key, title in choices), value)
                for name, label, choices, value in self.state.form
            )
        except (TypeError, ValueError):
            return ()

    @form.setter
    def form(self, fields):
        self.state.form = [[f.name, f.label, [list(c) for c in f.choices], f.value] for f in fields]
        self.save()
