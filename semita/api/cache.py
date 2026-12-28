"""Answers on disk with their ETag, one file per key.

A file is one line of JSON (key, ETag, size and checksum of the body) and
the body. Its modification time is the last time the server confirmed it,
its access time the last use; both are set here, not by the file system.
A damaged file is deleted and counts as missing. Safe from any thread."""

import contextlib
import hashlib
import json
import logging
import os
import shutil
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

_PART = ".part"
# A part file older than this belongs to no running write.
_STALE_PART = 600


@dataclass(frozen=True, slots=True)
class Entry:
    body: bytes
    etag: str
    checked: float  # time.time() of the server's last word


class DiskCache:
    def __init__(self, directory, limit):
        """`limit` in bytes; the longest unused files go first."""
        self.directory = Path(directory)
        self.limit = limit
        self._lock = threading.Lock()
        self._size = None  # unknown until the first write

    def get(self, key):
        path = self._path(key)
        try:
            data = path.read_bytes()
            modified = path.stat().st_mtime
        except OSError:
            return None
        head, _, body = data.partition(b"\n")
        try:
            meta = json.loads(head)
            good = meta["key"] == key and meta["sha256"] == hashlib.sha256(body).hexdigest()
            etag = str(meta["etag"])
        except (ValueError, KeyError, TypeError):
            good = False
        if not good:
            log.debug("damaged cache file dropped")
            self.remove(key)
            return None
        self._set_times(path, modified)
        return Entry(body, etag, modified)

    def put(self, key, body, etag):
        """Never fails: without space the app works without cache."""
        meta = {"key": key, "etag": etag, "sha256": hashlib.sha256(body).hexdigest()}
        data = json.dumps(meta).encode() + b"\n" + body
        part = None
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                dir=self.directory, suffix=_PART, delete=False
            ) as file:
                part = file.name
                file.write(data)
            os.replace(part, self._path(key))
        except OSError as error:
            log.warning("cannot write the cache: %s", error.strerror)
            if part is not None:
                with contextlib.suppress(OSError):
                    os.unlink(part)
            return
        self._grown(len(data))

    def confirm(self, key):
        """The server said that the file is still current."""
        self._set_times(self._path(key), time.time())

    def remove(self, key):
        with contextlib.suppress(OSError):
            self._path(key).unlink()

    def size(self):
        return sum(size for _used, size, _path in self._files())

    def count(self):
        return len(self._files())

    def clear(self):
        for _used, _size, path in self._files():
            with contextlib.suppress(OSError):
                path.unlink()
        with self._lock:
            self._size = None

    # Deleting with a way back

    @property
    def _aside(self):
        return self.directory.with_name(f"{self.directory.name}.deleted")

    def set_aside(self):
        """Empty the cache; restore() brings the files back until drop()."""
        self.drop()
        with contextlib.suppress(OSError):
            os.rename(self.directory, self._aside)
        with self._lock:
            self._size = None

    def restore(self):
        """Files written meanwhile are newer and stay."""
        with contextlib.suppress(OSError):
            self.directory.mkdir(parents=True, exist_ok=True)
            for path in self._aside.iterdir():
                if not (self.directory / path.name).exists():
                    os.replace(path, self.directory / path.name)
        self.drop()
        with self._lock:
            self._size = None

    def drop(self):
        shutil.rmtree(self._aside, ignore_errors=True)

    def _path(self, key):
        return self.directory / hashlib.sha256(key.encode()).hexdigest()

    def _set_times(self, path, modified):
        with contextlib.suppress(OSError):
            os.utime(path, (time.time(), modified))

    def _files(self):
        files = []
        try:
            with os.scandir(self.directory) as entries:
                for entry in entries:
                    # Another thread may just have removed it.
                    with contextlib.suppress(OSError):
                        stat = entry.stat()
                        files.append((stat.st_atime, stat.st_size, Path(entry.path)))
        except OSError:
            pass
        return files

    def _grown(self, size):
        """Counts replaced files twice, so the real size is looked up
        before anything is deleted."""
        with self._lock:
            if self._size is not None:
                self._size += size
                if self._size <= self.limit:
                    return
            files = sorted(self._files())
            total = sum(size for _used, size, _path in files)
            old = time.time() - _STALE_PART
            # Some room below the limit, or every write would tidy up.
            goal = self.limit * 0.9 if total > self.limit else self.limit
            for used, size, path in files:
                part = path.suffix == _PART
                if (part and used < old) or (not part and total > goal):
                    with contextlib.suppress(OSError):
                        path.unlink()
                        total -= size
            self._size = total
