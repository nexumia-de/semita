"""Loads tiles in a few threads and keeps their textures. Without GTK."""

import logging
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass

log = logging.getLogger(__name__)

# Few requests at a time: the server runs an event.
WORKERS = 4
# Textures kept; one is 257 x 257 x 4 bytes, together about 65 MB.
MEMORY = 250
# Seconds before a failed tile is asked for again, doubled each time.
FIRST_RETRY, LAST_RETRY = 2, 300
# So many failures in a row mean the server is away: all tiles wait.
AWAY = 4
# The server will not have such a tile later either.
NEVER = (400, 404, 410)
# Seconds after which a thread without work ends.
IDLE = 5


@dataclass
class _Entry:
    texture: object
    fresh: bool


class TileLoader:
    """`fetch(url)` returns the picture's bytes or raises; an exception
    with `status` 404 means there is no such tile. `decode(bytes)` makes
    the texture. Both, and `on_ready()` after each new texture, are called
    in a worker thread."""

    def __init__(
        self, fetch, url_for, decode, on_ready, *, theme=0, disk=None, clock=time.monotonic
    ):
        self._fetch = fetch
        self._url_for = url_for
        self._decode = decode
        self._on_ready = on_ready
        self._theme = theme
        self._disk = disk
        self._clock = clock
        self._work = threading.Condition()
        self._wanted = ()
        self._entries = OrderedDict()
        self._active = set()
        self._looked_on_disk = set()
        self._missing = set()
        self._retries = {}  # tile → (failures, not before)
        self._failures = 0  # in a row, of any tile
        self._paused_until = 0
        self._threads = 0
        self._generation = 0  # the map's, raised by reload()

    def get(self, tile):
        """The texture, or None while it is not there."""
        with self._work:
            entry = self._entries.get(tile)
            if entry is None:
                return None
            self._entries.move_to_end(tile)
            return entry.texture

    def request(self, tiles):
        """Load these tiles, the first ones first, and forget earlier
        requests that have not started."""
        tiles = tuple(tiles)
        with self._work:
            if tiles == self._wanted:
                return
            self._wanted = tiles
            tile, delay = self._next()
            if tile is None and delay is None:
                return
            while self._threads < WORKERS:
                self._threads += 1
                threading.Thread(target=self._run, name="tiles", daemon=True).start()
            self._work.notify_all()

    def reload(self):
        """The map changed: ask for every tile again, showing the old ones
        until the new ones are there."""
        if self._disk:
            self._disk.expire()
        with self._work:
            self._generation += 1
            for entry in self._entries.values():
                entry.fresh = False
            self._missing.clear()
            self._retries.clear()
            self._failures = self._paused_until = 0
            wanted, self._wanted = self._wanted, ()
        self.request(wanted)

    def _next(self):
        """(tile to work on, None), or (None, seconds until there is one);
        both None when everything is done. With the lock held."""
        now = self._clock()
        delays = []
        for tile in self._wanted:
            if tile in self._active or tile in self._missing:
                continue
            entry = self._entries.get(tile)
            if entry and entry.fresh:
                continue
            if self._disk and not entry and tile not in self._looked_on_disk:
                return tile, None
            start = max(self._paused_until, self._retries.get(tile, (0, 0))[1])
            if start <= now:
                return tile, None
            delays.append(start - now)
        return None, min(delays, default=None)

    def _run(self):
        while True:
            with self._work:
                tile, delay = self._next()
                if tile is None:
                    if not self._work.wait(IDLE if delay is None else delay) and delay is None:
                        self._threads -= 1
                        return
                    continue
                self._active.add(tile)
                look_on_disk = self._disk and tile not in self._entries
                look_on_disk = look_on_disk and tile not in self._looked_on_disk
                generation = self._generation
            try:
                if look_on_disk:
                    self._from_disk(tile)
                else:
                    self._from_server(tile, generation)
            finally:
                with self._work:
                    self._active.discard(tile)

    def _from_disk(self, tile):
        found = self._disk.get(tile, self._theme)
        with self._work:
            self._looked_on_disk.add(tile)
        if not found:
            return
        data, fresh = found
        try:
            texture = self._decode(data)
        except Exception as error:  # GLib.Error, or whatever the decoder raises
            log.debug("damaged tile on disk %s: %s", tile, error)
            self._disk.remove(tile, self._theme)
            return
        self._keep(tile, texture, fresh)

    def _from_server(self, tile, generation):
        try:
            data = self._fetch(self._url_for(tile))
            texture = self._decode(data)
        except Exception as error:  # of the caller's client: any kind
            self._failed(tile, error)
            return
        with self._work:
            self._failures = 0
            self._retries.pop(tile, None)
            fresh = generation == self._generation
        self._keep(tile, texture, fresh)
        if self._disk and fresh:
            self._disk.put(tile, self._theme, data)

    def _failed(self, tile, error):
        log.debug("no tile %s: %s", tile, error)
        with self._work:
            if getattr(error, "status", None) in NEVER:
                self._missing.add(tile)
                return
            now = self._clock()
            count = self._retries.get(tile, (0, 0))[0] + 1
            self._retries[tile] = (count, now + min(LAST_RETRY, FIRST_RETRY * 2 ** (count - 1)))
            self._failures += 1
            if self._failures >= AWAY:
                pause = min(LAST_RETRY, FIRST_RETRY * 2 ** (self._failures // AWAY))
                self._paused_until = now + pause

    def _keep(self, tile, texture, fresh):
        with self._work:
            self._entries[tile] = _Entry(texture, fresh)
            self._entries.move_to_end(tile)
            # Never throw away what one large window shows at once.
            while len(self._entries) > max(MEMORY, 2 * len(self._wanted)):
                old, _ = self._entries.popitem(last=False)
                self._looked_on_disk.discard(old)
        self._on_ready()
