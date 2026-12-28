"""GET with a copy on disk: ask with the ETag, keep the copy on 304, fall
back to it when the server does not answer."""

import time
from dataclasses import dataclass
from typing import Any

from phosh_toolkit import http
from phosh_toolkit.redirects import origin

from semita.api import errors
from semita.api.backoff import Backoff

TIMEOUT = 15


@dataclass(frozen=True, slots=True)
class Reply:
    """`value` is what `parse` made of the body, the body without one.
    `live` is False when the server did not answer and this is the last
    good copy."""

    value: Any
    live: bool


class Fetcher:
    """Blocking and safe from any thread. `client` is a phosh_toolkit
    http.Client, shared by all fetchers of a server as is `backoff`."""

    def __init__(self, client, cache, backoff=None):
        self._client = client
        self.cache = cache
        self.backoff = backoff or Backoff()

    def online(self, url):
        """Did the server of `url` answer the last request, whoever made
        it? None before the first."""
        return self.backoff.online.get(origin(url))

    def fetch(self, url, headers=None, *, max_age=0, cancellable=None):
        """The body of `url`, from the server or the last good copy."""
        return self.get(url, headers, max_age=max_age, cancellable=cancellable).value

    def get(self, url, headers=None, *, parse=bytes, max_age=0, timeout=TIMEOUT, cancellable=None):
        """Reply for `url`. A copy confirmed less than `max_age` seconds
        ago is used without asking. `parse` raises ValueError, KeyError
        or TypeError for a body the app cannot use, which is then not
        stored. Raises NotFound, Refused and Cancelled in any case,
        Offline and ServerError only without a copy."""
        headers = dict(headers or {})
        key = _key(url, headers)
        entry, value = self._read(key, parse)
        if entry is not None:
            if 0 <= time.time() - entry.checked < max_age:
                return Reply(value, True)
            if entry.etag:
                headers["If-None-Match"] = entry.etag
        try:
            pause = self.backoff.error(origin(url))
            if pause is not None:
                raise type(pause)(str(pause), pause.status)
            response = self.request("GET", url, headers, timeout=timeout, cancellable=cancellable)
            if response.status == 304:
                if entry is None:
                    raise errors.ServerError("Unexpected answer", 304)
                self.cache.confirm(key)
                return Reply(value, True)
            value = parsed(parse, response.body)
            self.cache.put(key, response.body, header(response, "ETag"))
            return Reply(value, True)
        except errors.NotFound:
            self.cache.remove(key)
            raise
        except (errors.Offline, errors.ServerError):
            if entry is None:
                raise
            return Reply(value, False)

    def stored(self, url, headers=None, *, parse=bytes, max_age=None):
        """The copy on disk without asking the server, or None; with
        `max_age` only one confirmed less than that many seconds ago."""
        entry, value = self._read(_key(url, headers or {}), parse)
        if entry is None:
            return None
        if max_age is not None and not 0 <= time.time() - entry.checked < max_age:
            return None
        return value

    def request(
        self,
        method,
        url,
        headers=None,
        body=None,
        *,
        page=False,
        timeout=TIMEOUT,
        cancellable=None,
    ):
        """The server's answer, without cache and even during a pause:
        for what the user just asked for. `page`: it may be a web page.
        Raises an ApiError."""
        server = origin(url)
        started = self.backoff.started()
        try:
            response = self._client.request(
                method, url, headers, body, timeout=timeout, cancellable=cancellable
            )
            if response.status != 304 and response.status >= 300:
                raise errors.ServerError(f"Unexpected answer {response.status}", response.status)
            if not page and header(response, "Content-Type").startswith("text/html"):
                # Nothing else the app asks for is a web page.
                raise errors.Offline("The network asks for a login")
        except http.HttpError as error:
            failure = errors.from_http(error)
            self._note(server, started, failure)
            raise failure from None
        except errors.ApiError as failure:
            self._note(server, started, failure)
            raise
        self._note(server, started, None)
        return response

    def _note(self, server, started, failure):
        if isinstance(failure, errors.Cancelled):
            return
        self.backoff.online[server] = not isinstance(failure, errors.Offline)
        if isinstance(failure, errors.Offline | errors.ServerError):
            self.backoff.failed(server, started, failure)
        else:
            self.backoff.succeeded(server)

    def _read(self, key, parse):
        entry = self.cache.get(key)
        if entry is None:
            return None, None
        try:
            return entry, parsed(parse, entry.body)
        except errors.ServerError:
            self.cache.remove(key)
            return None, None


def header(response, name):
    """HTTP/2 servers send lower-case names."""
    for key, value in response.headers.items():
        if key.lower() == name.lower():
            return value
    return ""


def _key(url, headers):
    """Titles in the answers depend on the language."""
    language = next((v for k, v in headers.items() if k.lower() == "accept-language"), "")
    return f"{language} {url}"


def parsed(parse, body):
    """parse(body); ServerError for a body the app cannot use."""
    try:
        return parse(body)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        raise errors.ServerError("The server sent something unexpected") from None
