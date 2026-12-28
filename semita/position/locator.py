"""The user's position while locating is on: scan, ask the server, wait.
Runs on the main loop; only the server is asked on a worker."""

import logging
from dataclasses import dataclass, field
from enum import StrEnum

from gi.repository import GLib, GObject
from phosh_toolkit import tasks

from semita.api import errors
from semita.position.access_points import boottime
from semita.position.networks import EventNetworks
from semita.position.pace import Pace
from semita.position.scanner import Reason, WifiScanner

log = logging.getLogger(__name__)

# Seconds a position is shown without a newer one, as in the web client.
KEEP = 75
# Seconds of rest after the server failed, as in the web client.
SERVER_REST = 20
# Seconds between two scans, however often the user asks.
MIN_GAP = 4
_NOT_HEARD = object()
_REASONS = {errors.Offline: Reason.OFFLINE, errors.Refused: Reason.REFUSED}


class State(StrEnum):
    OFF = "off"
    SEARCHING = "searching"
    LOCATED = "located"
    NOT_AT_VENUE = "not-at-venue"  # no network of the event is heard
    UNAVAILABLE = "unavailable"  # `reason` tells why


@dataclass(frozen=True, slots=True)
class Fix:
    """A position; no values in the repr, so none gets into a log."""

    level: int = field(repr=False)
    x: float = field(repr=False)
    y: float = field(repr=False)
    precision: float | None = field(repr=False)  # radius in metres
    time: float = field(repr=False)  # of the scan, seconds of CLOCK_BOOTTIME
    location: object = field(repr=False)  # semita.api Location, for a route


class Locator(GObject.Object):
    """See docs/locator.md. Off until start(); stop() ends everything
    and forgets the position."""

    __gsignals__ = {
        # Read the attributes `state` and `reason`, or `fix`.
        "state-changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "fix-changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
    }

    def __init__(self, client, *, scanner=None, pace=None, keep=KEEP, clock=boottime):
        super().__init__()
        self.state = State.OFF
        self.reason = None
        self.fix = None
        self._client = client
        self._scanner = scanner or WifiScanner()
        self._pace = pace or Pace()
        self._networks = EventNetworks(client)
        self._keep = keep
        self._clock = clock
        self._visible = True
        self._outcome = (State.OFF, None)  # of the last try
        self._round = None  # the scan or question under way
        self._scan = None
        self._started = None  # when the last scan began
        self._timer = 0
        self._expiry = 0

    def start(self):
        """The user agreed to locating."""
        if self.state is not State.OFF:
            return
        self._outcome = (State.SEARCHING, None)
        self._update(None)
        self.refresh()

    def stop(self):
        """Also when the window closes."""
        self._halt()
        self._outcome = (State.OFF, None)
        self._update(None)

    def set_visible(self, visible):
        """False while nobody sees the map: no scan and no question."""
        if visible == self._visible:
            return
        self._visible = visible
        if self.state is State.OFF:
            return
        if visible:
            self._drop_old()
            self.refresh()
        else:
            self._halt()

    def refresh(self):
        """Scan now, e.g. because the user tapped the locate button."""
        if self._outcome[0] is State.OFF or not self._visible:
            return
        self._pace.reset()
        if self._round is None:
            wait = 0 if self._started is None else self._started + MIN_GAP - self._clock()
            self._schedule(wait)

    # One round

    def _schedule(self, seconds):
        self._cancel_timer()
        self._timer = GLib.timeout_add(max(int(seconds * 1000), 0), self._begin)

    def _begin(self):
        self._timer = 0
        self._started = self._clock()
        # An answer to another round is stale.
        self._round = this = object()
        self._scan = self._scanner.scan(
            lambda scan, error: self._on_scan(this, scan, error),
        )
        return GLib.SOURCE_REMOVE

    def _on_scan(self, this, scan, error):
        if this is not self._round:
            return
        self._scan = None
        if error is not None:
            if not hasattr(error, "reason"):
                log.error("scan failed", exc_info=error)
            self._failed(getattr(error, "reason", Reason.NO_NETWORK_MANAGER))
            return
        measured = self._clock()
        tasks.run(
            self._ask,
            lambda answer, error: self._on_answer(this, measured, answer, error),
            scan,
        )

    def _ask(self, scan):
        """On a worker. Without a network of the event nothing is sent."""
        peers = self._networks.peers(scan)
        return self._client.locate(peers) if peers else _NOT_HEARD

    def _on_answer(self, this, measured, answer, error):
        if this is not self._round:
            return
        if error is not None:
            reason = _REASONS.get(type(error), Reason.SERVER)
            self._failed(reason, SERVER_REST)
        elif answer is _NOT_HEARD:
            self._pace.missed()
            self._finish(State.NOT_AT_VENUE)
        elif answer is None or answer.location.point is None:
            self._pace.missed()
            self._finish(State.SEARCHING)
        else:
            point = answer.location.point
            fix = Fix(point.level, point.x, point.y, answer.precision, measured, answer.location)
            self._pace.found(fix.level, fix.x, fix.y)
            self._finish(State.LOCATED, fix=fix)

    def _failed(self, reason, rest=0):
        self._pace.missed(rest)
        self._finish(State.UNAVAILABLE, reason)

    def _finish(self, state, reason=None, fix=None):
        self._round = None
        self._outcome = (state, reason)
        self._schedule(self._started + self._pace.interval - self._clock())
        # Last: the listeners may stop the locator.
        self._update(self.fix if fix is None else fix)

    # State

    def _update(self, fix):
        """Take over `fix` and the state. A position counts until it is
        too old, whatever came after."""
        state, reason = self._outcome
        if fix is not None:
            state, reason = State.LOCATED, None
        elif state is State.LOCATED:
            state = State.SEARCHING
        new_fix = fix is not self.fix
        new_state = (state, reason) != (self.state, self.reason)
        self.fix, self.state, self.reason = fix, state, reason
        if new_fix:
            self._restart_expiry()
            self.emit("fix-changed")
        if new_state:
            self.emit("state-changed")

    def _restart_expiry(self):
        if self._expiry:
            GLib.source_remove(self._expiry)
            self._expiry = 0
        if self.fix is not None:
            self._expiry = GLib.timeout_add(int(self._keep * 1000), self._on_expired)

    def _on_expired(self):
        self._expiry = 0
        self._update(None)
        return GLib.SOURCE_REMOVE

    def _drop_old(self):
        """The timer stood still while the phone slept."""
        if self.fix is not None and self._clock() - self.fix.time >= self._keep:
            self._update(None)

    def _halt(self):
        self._round = None
        if self._scan is not None:
            self._scan.cancel()
            self._scan = None
        self._cancel_timer()

    def _cancel_timer(self):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
