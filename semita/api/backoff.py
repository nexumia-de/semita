"""Waiting after errors, so that a server in trouble is left alone."""

import threading
import time

LONGEST = 60


class Backoff:
    """Per origin: the second failure in a row starts a pause of 2 s that
    doubles up to a minute; an answer ends it. Requests that were already
    running when a pause began do not make it longer."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._state = {}  # origin: (failures, start of the pause, its end, error)

    def error(self, origin):
        """The error that caused the running pause, or None."""
        with self._lock:
            _failures, _begin, end, error = self._state.get(origin, (0, 0, 0, None))
        return error if self._clock() < end else None

    def started(self):
        """To be handed to failed()."""
        return self._clock()

    def failed(self, origin, started, error):
        with self._lock:
            failures, begin, _end, _error = self._state.get(origin, (0, None, 0, None))
            if begin is not None and started < begin:
                return
            now = self._clock()
            pause = min(2 ** min(failures, 6), LONGEST) if failures else 0
            self._state[origin] = (failures + 1, now if pause else None, now + pause, error)

    def succeeded(self, origin):
        with self._lock:
            self._state.pop(origin, None)

    def reset(self):
        with self._lock:
            self._state.clear()
