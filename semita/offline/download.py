"""Loads the tiles of a Plan into the client's cache: one after the other
with a rest in between, since the server runs an event
(docs/decisions/offline-download.md)."""

import logging
import time
from enum import StrEnum
from functools import partial

from gi.repository import GLib, GObject
from phosh_toolkit import tasks

from semita.api import NotFound, Offline, ServerError
from semita.map import tiles
from semita.offline.storage import Record

log = logging.getLogger(__name__)

# Milliseconds of rest after each request.
REST = 200
# About how long a request takes, for the estimate.
ANSWER = 150
# Seconds until the next try after failures in a row; then it stops.
PAUSES = (5, 15, 45)
# Tiles looked up on disk in one go.
LOOK = 50
# Requests between two notes on disk of how far it is.
NOTE = 20


class NoRoom(Exception):
    """The disk does not take the tiles."""

    kind = "storage"


class Phase(StrEnum):
    IDLE = "idle"
    RUNNING = "running"
    FAILED = "failed"  # `error` tells why; start() goes on


class Download(GObject.Object):
    """Belongs to one client. Goes on while its dialog is closed, stops
    with cancel(). `record` tells how far it is, also of an earlier run."""

    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, client, storage, *, rest=REST, pauses=PAUSES):
        super().__init__()
        self.phase = Phase.IDLE
        self.error = None
        self.record = storage.load()
        self._client = client
        self._storage = storage
        self._rest = rest
        self._pauses = pauses
        self._run = None  # an answer to another run is stale
        self._timer = 0
        self._urls = ()
        self._failures = 0
        self._unsaved = 0

    @staticmethod
    def minutes(count):
        return max(1, round(count * (REST + ANSWER) / 60_000))

    def start(self, plan, settings):
        """Load what is missing. Goes on with an unfinished download of the
        same map; otherwise every tile is asked for again, with its ETag."""
        if self.phase is Phase.RUNNING or not plan.tiles:
            return
        base = self._client.tile_base(settings)
        self._urls = tuple(tiles.tile_url(base, tile) for tile in plan.tiles)
        self._run = run = object()
        self._failures = self._unsaved = 0
        self._set(Phase.RUNNING)
        tasks.run(self._prepare, partial(self._prepared, run))

    def cancel(self):
        """start() goes on from here."""
        if self.phase is not Phase.RUNNING:
            return
        self._stop()
        self._storage.save(self.record)
        self._set(Phase.IDLE)

    def forget(self, record=None):
        """The files were deleted, or are back with their `record`."""
        self._stop()
        self.record = record or Record()
        self._set(Phase.IDLE)

    # One run

    def _prepare(self):
        """The version of the map, and the places for the search."""
        updates = self._client.updates()
        for call in (self._client.settings, self._client.bounds, self._client.levels):
            call()
        self._client.locations()
        self._client.locations(searchable=True)
        return updates.map

    def _prepared(self, run, version, error):
        if run is not self._run:
            return
        if error is not None:
            self._fail(error)
            return
        old = self.record
        goes_on = old.partial and old.version == version and old.total == len(self._urls)
        started = old.started if goes_on else time.time()
        updates = old.complete or old.updates
        self.record = Record(version, started, 0, 0, len(self._urls), updates)
        self._storage.save(self.record)
        self._step(run)

    def _step(self, run):
        self._timer = 0
        done = self.record.done
        if done >= len(self._urls):
            self._finish()
        else:
            work = self._urls[done : done + LOOK]
            tasks.run(self._load, partial(self._loaded, run), work, self.record.started)
        return GLib.SOURCE_REMOVE

    def _load(self, urls, started):
        """Pass over the tiles confirmed since `started` and ask for the
        first other one. (how many are done, whether one was asked for)"""
        for number, url in enumerate(urls, 1):
            if self._client.has_tile(url, max(time.time() - started, 0)):
                continue
            try:
                reply = self._client.tile_reply(url, renew=True)
            except NotFound:
                pass  # nothing is drawn there
            else:
                if not reply.live:
                    raise Offline("Only the old copy")
                # The cache never fails; a second for the file's clock.
                if not self._client.has_tile(url, time.time() - started + 1):
                    raise NoRoom("Not stored")
            return number, True
        return len(urls), False

    def _loaded(self, run, result, error):
        if run is not self._run:
            return
        if isinstance(error, Offline | ServerError) and self._failures < len(self._pauses):
            self._timer = GLib.timeout_add(
                int(self._pauses[self._failures] * 1000), self._step, run
            )
            self._failures += 1
            return
        if error is not None:
            self._fail(error)
            return
        count, asked = result
        self._failures = 0
        self.record.done += count
        self._unsaved += 1
        if self._unsaved >= NOTE:
            self._unsaved = 0
            self._storage.save(self.record)
        self.emit("changed")
        self._timer = GLib.timeout_add(self._rest if asked else 0, self._step, run)

    def _finish(self):
        self._stop()
        self.record.finished = time.time()
        self._storage.save(self.record)
        self._set(Phase.IDLE)

    def _fail(self, error):
        log.debug("download stopped: %s", error)
        self._stop()
        self._storage.save(self.record)
        self._set(Phase.FAILED, error)

    def _stop(self):
        self._run = None
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def _set(self, phase, error=None):
        self.phase, self.error = phase, error
        self.emit("changed")
