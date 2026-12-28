"""Which access points may leave the phone: those of the networks the
server finds positions with (docs/decisions/positioning.md)."""

import logging

from semita.api import errors
from semita.position.access_points import boottime

log = logging.getLogger(__name__)

# Seconds until the server's page is read again when it did not tell the
# names, e.g. because the Wi-Fi's login page answered.
RETRY = 600


class EventNetworks:
    """Blocking; used by one worker at a time."""

    def __init__(self, client, clock=boottime):
        self._client = client
        self._clock = clock
        self._names = ()
        self._again = None  # when to ask again; None: at once

    def peers(self, scan):
        """The peers of `scan` to send. If the server does not name its
        networks, only those of the network the phone is connected to."""
        names = self._get()
        if not names and scan.connected is not None:
            names = (scan.connected,)
        return scan.of(names)

    def _get(self):
        if self._again is None or self._clock() >= self._again:
            try:
                self._names = self._client.wifi_names()
                self._again = float("inf")
            except errors.Offline:
                raise
            except errors.ApiError as error:
                log.debug("no network names: %s", error.kind)
                self._again = self._clock() + RETRY
        return self._names
