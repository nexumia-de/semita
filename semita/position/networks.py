"""Which access points may leave the phone: those of the networks the
server finds positions with (docs/decisions/positioning.md)."""

import logging

from semita.api import errors
from semita.position.access_points import boottime

log = logging.getLogger(__name__)

# Seconds until the server's page is read again after it failed, doubled
# with every further failure up to MAX_RETRY.
RETRY = 10
MAX_RETRY = 120
# The same for a page that names no network.
NONE_NAMED_RETRY = 600


class EventNetworks:
    """Blocking; used by one worker at a time. The names are those of the
    server, never guessed: without them nothing may be sent."""

    def __init__(self, client, clock=boottime):
        self._client = client
        self._clock = clock
        self._names = None  # None: not known
        self._failure = None  # why the last read failed
        self._delay = 0  # of the last retry
        self._again = 0  # when to read the page again

    def peers(self, scan):
        """The peers of `scan` to send. An ApiError if the names are not
        known, so that "none heard" is never said by mistake."""
        if self._clock() >= self._again:
            self._read()
        if self._names:
            return scan.of(self._names)
        if self._failure is not None:
            failure = self._failure
            raise type(failure)(str(failure), failure.status)
        raise errors.ServerError("The server names no Wi-Fi network")

    def _read(self):
        try:
            names = self._client.wifi_names()
        except errors.ApiError as error:
            log.debug("no network names: %s", error.kind)
            self._failure = error
            # The server was not reached: asking again costs it nothing.
            if not isinstance(error, errors.Offline):
                self._delay = min(max(2 * self._delay, RETRY), MAX_RETRY)
                self._again = self._clock() + self._delay
            # The last good ones, of an earlier run if need be.
            self._names = self._names or self._client.wifi_names(stored=True)
        else:
            self._names = names
            self._failure = None
            self._delay = 0
            self._again = self._clock() + (float("inf") if names else NONE_NAMED_RETRY)
