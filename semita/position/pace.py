"""How long to wait between two scans."""

import math

# Metres between two positions that are more than noise.
MOVED = 5


class Pace:
    """Seconds from the start of one scan to the start of the next:
    `fastest` while the user moves, doubling up to `settled` while the
    position stays the same and up to `lost` without one.

    NetworkManager scans at most every 8 seconds while connected, and the
    server's own web client sends at most every 4 and usually every 30."""

    def __init__(self, fastest=8, settled=30, lost=60):
        self.fastest = fastest
        self.settled = settled
        self.lost = lost
        self.interval = fastest
        self._anchor = None  # (level, x, y) where the user settled

    def reset(self):
        """The user looks at the map again or asked for the position."""
        self.interval = self.fastest

    def found(self, level, x, y):
        anchor = self._anchor
        same_level = anchor is not None and anchor[0] == level
        if same_level and math.dist(anchor[1:], (x, y)) <= MOVED:
            self.interval = min(self.interval * 2, self.settled)
        else:
            self._anchor = (level, x, y)
            self.interval = self.fastest

    def missed(self, at_least=0):
        """No position; `at_least` seconds of rest after an error."""
        self._anchor = None
        self.interval = min(max(self.interval * 2, at_least), self.lost)
