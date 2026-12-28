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
# Seconds before a tile without a good answer is asked for again, doubled
# each time. Whether the server is left alone meanwhile is up to `fetch`,
# which knows about all requests: the last pause is short, so that tiles
# come back soon after the network.
FIRST_RETRY, LAST_RETRY = 2, 30
# The server will not have such a tile later either.
NEVER = (400, 404, 410)
# Seconds after which a thread without work ends.
IDLE = 5


@dataclass
class _Entry:
    texture: object
    fresh: bool


class TileLoader:
    """`fetch(url, renew)` returns a reply with the picture as `value`; with
    `live` False it is an old copy, shown and asked for again later. With
    `renew` a copy must not be used without asking the server. It may raise;
    an exception with `status` 404 means there is no such tile.
    `decode(bytes)` makes the texture. Both, and `on_ready()` after each new
    texture and when a tile starts failing, are called in a worker thread."""

    def __init__(self, fetch, url_for, decode, on_ready, *, clock=time.monotonic):
        self._fetch = fetch
        self._url_for = url_for
        self._decode = decode
        self._on_ready = on_ready
        self._clock = clock
        self._work = threading.Condition()
        self._wanted = ()
        self._entries = OrderedDict()
        self._active = set()
        self._missing = set()
        self._retries = {}  # tile → (failures, not before)
        self._threads = 0
        self._generation = 0  # the map's, raised by reload()
        self._renewed = set()  # tiles asked for since the last reload()

    def get(self, tile):
        """The texture, or None while it is not there."""
        with self._work:
            entry = self._entries.get(tile)
            if entry is None:
                return None
            self._entries.move_to_end(tile)
            return entry.texture

    def failing(self, tile):
        """Whether the last try failed; it is asked for again later."""
        with self._work:
            return tile in self._retries

    def request(self, tiles):
        """Load these tiles, the first ones first, and forget earlier
        requests that have not started."""
        tiles = tuple(tiles)
        with self._work:
            if tiles == self._wanted:
                return
            self._wanted = tiles
            self._start()

    def reload(self):
        """The map changed: ask for every tile again, showing the old ones
        until the new ones are there."""
        with self._work:
            self._generation += 1
            self._renewed.clear()
            for entry in self._entries.values():
                entry.fresh = False
            self._missing.clear()
            self._retries.clear()
            self._start()

    def retry_now(self):
        """The network is back: do not wait with the tiles that failed."""
        with self._work:
            self._retries.clear()
            self._start()

    def _start(self):
        """Threads for what is wanted, if anything. With the lock held."""
        if self._next() == (None, None):
            return
        while self._threads < WORKERS:
            self._threads += 1
            threading.Thread(target=self._run, name="tiles", daemon=True).start()
        self._work.notify_all()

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
            start = self._retries.get(tile, (0, 0))[1]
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
                generation = self._generation
                renew = generation > 0 and tile not in self._renewed
            try:
                self._load(tile, generation, renew)
            finally:
                with self._work:
                    self._active.discard(tile)

    def _load(self, tile, generation, renew):
        try:
            reply = self._fetch(self._url_for(tile), renew)
            texture = self._decode(reply.value)
        except Exception as error:  # of the caller's client: any kind
            log.debug("no tile %s: %s", tile, error)
            with self._work:
                if generation != self._generation:
                    return  # about the map before reload(): ask again
                if getattr(error, "status", None) in NEVER:
                    self._missing.add(tile)
                    return
                first = tile not in self._retries
                self._wait(tile)
            if first:
                self._on_ready()
            return
        with self._work:
            current = generation == self._generation
            if reply.live:
                self._retries.pop(tile, None)
                if current:
                    self._renewed.add(tile)
            elif current:
                self._wait(tile)
        self._keep(tile, texture, reply.live and current)

    def _wait(self, tile):
        count = self._retries.get(tile, (0, 0))[0] + 1
        pause = min(LAST_RETRY, FIRST_RETRY * 2 ** (count - 1))
        self._retries[tile] = (count, self._clock() + pause)

    def _keep(self, tile, texture, fresh):
        with self._work:
            self._entries[tile] = _Entry(texture, fresh)
            self._entries.move_to_end(tile)
            # Never throw away what one large window shows at once.
            while len(self._entries) > max(MEMORY, 2 * len(self._wanted)):
                self._entries.popitem(last=False)
        self._on_ready()
