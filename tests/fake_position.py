"""An invented position for looking at the app without NetworkManager
(SEMITA_POSITION, docs/dev-environment.md). The place is described by the
server the app uses; nothing about real networks is read or sent."""

import math

from semita.api import models
from semita.api.position import Position, WifiPeer
from semita.position import Locator, Pace, Reason
from semita.position.access_points import Scan
from semita.position.scanner import ScanError

STEP = 7  # metres between two answers of "walk"
PRECISION = 6


class _Scanner:
    def __init__(self, what):
        self._what = what

    def scan(self, done):
        if self._what in list(Reason):
            done(None, ScanError(Reason(self._what)))
        else:
            name = "Other" if self._what == "not-at-venue" else "Event"
            done(Scan((WifiPeer("02:00:00:00:00:01", name, -60),)), None)
        return self

    def cancel(self):
        pass


class _Server:
    def __init__(self, client, what):
        self._client = client
        self._what = what
        self._count = 0

    def wifi_names(self, stored=False):
        return ("Event",)

    def locate(self, _peers):
        if self._what == "searching":
            return None
        levels = self._client.levels(stored=True) or self._client.levels()
        settings = self._client.settings(stored=True) or self._client.settings()
        box = settings.initial_bounds
        level = next(level for level in levels if level.id == settings.initial_level)
        turn = self._count * STEP / 60 if self._what == "walk" else 0
        self._count += 1
        x = (box.left + box.right) / 2 + 60 * math.cos(turn) - 60
        y = (box.bottom + box.top) / 2 + 60 * math.sin(turn)
        place = self._client.location(models.custom_id(level, x, y))
        return Position(place, PRECISION)


def locator(client, what):
    """`what`: "still", "walk", "searching", "not-at-venue" or a Reason."""
    return Locator(_Server(client, what), scanner=_Scanner(what), pace=Pace(4, 4, 4))
