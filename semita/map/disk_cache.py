"""Tile pictures in a folder, limited in size."""

import contextlib
import logging
import os
import tempfile
import threading
import time
from pathlib import Path

log = logging.getLogger(__name__)

SUFFIX = ".png"


class DiskCache:
    """One folder per server and map. `limit` in bytes, None for no limit;
    a picture older than `max_age` seconds is still used but asked for
    again."""

    def __init__(self, folder, limit=200_000_000, max_age=3600, clock=time.time):
        self.folder = Path(folder)
        self.limit = limit
        self.max_age = max_age
        self._clock = clock
        self._fresh_since = 0
        self._lock = threading.Lock()
        self._size = None  # unknown until the first write

    def _path(self, tile, theme):
        name = f"{theme}{SUFFIX}"
        return self.folder / str(tile.level) / str(tile.zoom) / str(tile.x) / str(tile.y) / name

    def get(self, tile, theme):
        """(picture, whether it needs no request), or None."""
        path = self._path(tile, theme)
        try:
            data, written = path.read_bytes(), path.stat().st_mtime
        except OSError:
            return None
        fresh = written >= self._fresh_since and self._clock() - written < self.max_age
        return data, fresh

    def put(self, tile, theme, data):
        """A full or read-only disk only costs the cache."""
        path = self._path(tile, theme)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            old = path.stat().st_size if path.exists() else 0
            handle, temporary = tempfile.mkstemp(dir=path.parent)
            try:
                with os.fdopen(handle, "wb") as file:
                    file.write(data)
                now = self._clock()
                os.utime(temporary, (now, now))
                os.replace(temporary, path)
            except BaseException:
                with contextlib.suppress(OSError):
                    os.unlink(temporary)
                raise
        except OSError as error:
            log.debug("tile not kept: %s", error)
            return
        if self.limit is not None:
            self._grown(len(data) - old)

    def remove(self, tile, theme):
        with contextlib.suppress(OSError):
            self._path(tile, theme).unlink()

    def expire(self):
        """The map changed: ask for every picture again."""
        self._fresh_since = self._clock()

    def _grown(self, size):
        with self._lock:
            if self._size is not None:
                self._size += size
                if self._size <= self.limit:
                    return
            self._prune()

    def _prune(self):
        """Count, and delete the oldest down to 90 % when over the limit."""
        files = []
        for path in self.folder.rglob(f"*{SUFFIX}"):
            with contextlib.suppress(OSError):
                stat = path.stat()
                files.append((stat.st_mtime, stat.st_size, path))
        self._size = sum(size for _, size, _ in files)
        if self._size <= self.limit:
            return
        for _, size, path in sorted(files):
            if self._size <= self.limit * 0.9:
                break
            with contextlib.suppress(OSError):
                path.unlink()
                self._size -= size
