"""Whether what the map shows tells where the user is. Such a view is not
kept on disk (docs/decisions/positioning.md)."""

import math

# Metres around a position that still say where somebody is.
NEAR = 50


class OwnPlace:
    """Remembers in memory where the map followed the user to. Only a view
    elsewhere is free again: neither another level, a small drag nor the end
    of positioning is enough. `view` is a Viewport."""

    def __init__(self):
        self._followed = None  # (x, y) the map was led to
        self._last = None  # the last position, followed or not
        self._passed = None  # an earlier one the map still shows

    def follow(self, x, y):
        self._followed = (x, y)

    def found(self, x, y, view):
        """A new position; `view` is what the map shows now, or None."""
        if view is not None and _within(view, self._last, NEAR):
            self._passed = self._last
        self._last = (x, y)

    def shown_in(self, view):
        # Less than a screen away it can be guessed from the zoom.
        screen = max(NEAR, min(view.width, view.height) / view.scale)
        return (
            _within(view, self._followed, screen)
            or _within(view, self._last, NEAR)
            or _within(view, self._passed, NEAR)
        )


def _within(view, place, metres):
    return place is not None and math.dist((view.x, view.y), place) <= metres
