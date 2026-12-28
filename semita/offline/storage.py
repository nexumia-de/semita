"""What is on disk for one server: its size, the last download and
deleting it with a way back. Everything here may block for a moment."""

import logging
from dataclasses import dataclass

from phosh_toolkit.settings import JsonStore

log = logging.getLogger(__name__)


@dataclass
class Record:
    """The last download, kept next to the cache it describes."""

    version: str = ""  # of the server's map
    started: float = 0  # time.time(); tiles confirmed since then are done
    finished: float = 0  # 0: not yet
    done: int = 0
    total: int = 0
    updates: bool = False  # a whole map was there before

    @property
    def complete(self):
        return bool(self.finished)

    @property
    def partial(self):
        return bool(self.started) and not self.finished


class Storage:
    """`client` is a semita.api.Client."""

    def __init__(self, client):
        self._caches = client.caches
        self._store = JsonStore(client.folder / "offline.json", Record)

    def load(self):
        try:
            record = self._store.load()
            float(record.started), float(record.finished), int(record.done), int(record.total)
        except (OSError, TypeError, ValueError) as error:
            log.debug("no record of a download: %s", error)
            return Record()
        return record

    def save(self, record):
        try:
            self._store.save(record)
        except OSError as error:
            log.warning("cannot save the state of the download: %s", error)

    def size(self):
        """Bytes of everything kept from the server."""
        return sum(cache.size() for cache in self._caches)

    def tiles(self):
        """(number, bytes) of the tiles kept."""
        return self._caches[1].count(), self._caches[1].size()

    def set_aside(self):
        """Delete everything; restore() brings it back until drop()."""
        for cache in self._caches:
            cache.set_aside()
        self.save(Record())

    def restore(self, record):
        for cache in self._caches:
            cache.restore()
        self.save(record)

    def drop(self):
        """Free the room; also of a deletion the app did not get to end."""
        for cache in self._caches:
            cache.drop()
