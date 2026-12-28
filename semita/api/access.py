"""What the server hands out for a while: the session key for positions
and the cookie for tiles. Both stay in memory and are never logged."""

import logging
import threading
import time
from urllib.parse import urlsplit

from semita.api import address

log = logging.getLogger(__name__)

TILE_COOKIE = "c3nav_tile_access"
# Ask for a new cookie this many seconds before the old one ends.
_MARGIN = 5
# After no cookie could be had: tiles load without it meanwhile.
_RETRY = 30


def _clock():
    """Goes on while the phone sleeps, as the server's clock does."""
    return time.clock_gettime(time.CLOCK_BOOTTIME)


class SessionKey:
    """`ask()` gets a new key from the server."""

    def __init__(self, ask):
        self._ask = ask
        self._lock = threading.Lock()
        self._key = None

    def get(self, refused=None):
        """The key; a new one if there is none or it is the `refused`
        one, which the server no longer accepts."""
        with self._lock:
            if self._key is None or self._key == refused:
                self._key = None
                self._key = self._ask()
            return self._key


class TileAccess:
    """`renew()` asks the server for updates and gives the answer's
    Set-Cookie to store()."""

    def __init__(self, server, renew, clock=_clock):
        self._host = urlsplit(server).hostname
        self._renew = renew
        self._clock = clock
        self._lock = threading.RLock()  # renew() ends in store()
        self._cookie = None  # (value, domain, whether subdomains get it)
        self._until = 0

    def headers(self, url):
        """The request headers for a tile; may ask the server first."""
        with self._lock:
            if self._clock() >= self._until:
                self._cookie = None
                self._until = self._clock() + _RETRY
                try:
                    self._renew()
                except Exception as error:
                    if not hasattr(error, "kind"):
                        raise
                    log.debug("no tile cookie: %s", error.kind)
            cookie = self._cookie
        if cookie is None or not address.is_private(url):
            return {}
        value, domain, subdomains = cookie
        host = urlsplit(url).hostname or ""
        if host == domain or (subdomains and host.endswith(f".{domain}")):
            return {"Cookie": f"{TILE_COOKIE}={value}"}
        return {}

    def store(self, set_cookie):
        """Take the cookie from a Set-Cookie header, if it is this one."""
        pair, *rest = set_cookie.split(";")
        name, _, value = pair.strip().partition("=")
        if name != TILE_COOKIE:
            return
        attributes = {}
        for part in rest:
            key, _, setting = part.strip().partition("=")
            attributes[key.lower()] = setting
        domain = attributes.get("domain", "").lstrip(".").lower()
        if domain and self._host != domain and not self._host.endswith(f".{domain}"):
            return
        try:
            seconds = int(attributes.get("max-age", 60))
        except ValueError:
            seconds = 60
        with self._lock:
            if seconds <= 0 or not value.strip('"'):
                # The server deletes the cookie of whoever has no access.
                self._cookie = None
                self._until = self._clock() + _RETRY
                return
            self._cookie = (value, domain or self._host, bool(domain))
            self._until = self._clock() + max(seconds - _MARGIN, 1)
