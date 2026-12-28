"""One c3nav server: its answers as typed values, its cache and its keys.

Every method blocks until the server answers; run them with
`semita.api.follow` or `phosh_toolkit.tasks.run`. Those with `stored`
return the copy on disk with `stored=True`, or None, without network."""

import json
from functools import partial
from urllib.parse import quote

from gi.repository import GLib
from phosh_toolkit import http
from phosh_toolkit.settings import app_dir

from semita import USER_AGENT
from semita.api import address, errors, models, page, position, route
from semita.api.access import SessionKey, TileAccess
from semita.api.backoff import Backoff
from semita.api.cache import DiskCache
from semita.api.fetch import Fetcher, Reply, header, parsed

# The server takes seconds for a long route.
ROUTE_TIMEOUT = 40
# Tiles wait for this one, and can do without it.
UPDATES_TIMEOUT = 8
DATA_LIMIT = 30 * 1024 * 1024
TILE_LIMIT = 300 * 1024 * 1024
# A schedule is some megabytes on a crowded network.
DOCUMENT_TIMEOUT = 40
# Tiles change rarely; not every look at the map has to ask again.
TILE_MAX_AGE = 600


class Client:
    """Make a new one when the server address or the language changes.
    `server` is an address as typed; AddressError if it is none."""

    def __init__(self, server=address.DEFAULT_ADDRESS, language=None):
        self.server = address.clean(server)
        self.language = language or system_language()
        self.folder = folder = app_dir("cache", "semita") / address.folder(self.server)
        connection = http.Client(USER_AGENT)
        backoff = Backoff()
        self._data = Fetcher(connection, DiskCache(folder / "data", DATA_LIMIT), backoff)
        self._tiles = Fetcher(connection, DiskCache(folder / "tiles", TILE_LIMIT), backoff)
        self._session = SessionKey(self._new_session)
        self._tile_access = TileAccess(self.server, self.updates)

    @property
    def online(self):
        """False when the server could not be reached the last time, None
        before the first request."""
        return self._data.online(self.server)

    @property
    def tile_cache(self):
        """The DiskCache of the tiles, for its size() and clear()."""
        return self._tiles.cache

    @property
    def caches(self):
        """The DiskCaches of all answers and of the tiles."""
        return self._data.cache, self._tiles.cache

    def retry_now(self):
        """End a pause after errors: the network changed or the user
        asked."""
        self._data.backoff.reset()

    # Map

    def settings(self, stored=False):
        return self._get("map/settings/", models.Settings.parse, stored)

    def bounds(self, stored=False):
        return self._get("map/bounds/", _bounds, stored)

    def levels(self, stored=False):
        """All levels by altitude; those with a button have no
        `on_top_of`."""
        return self._get("mapdata/levels/", models.parse_levels, stored)

    def locations(self, stored=False, *, searchable=False):
        """All places, or those for a SearchIndex in its order."""
        query = "?searchable=true" if searchable else ""
        return self._get(f"map/locations/{query}", models.parse_locations, stored)

    def location(self, id_or_slug, stored=False):
        """One place by its id or slug, or a point by its custom_id()."""
        return self._get(_location_path(id_or_slug), models.Location.parse, stored)

    def details(self, location_id, stored=False):
        path = f"map/locations/{_quoted(location_id)}/display/"
        return self._get(path, models.Details.parse, stored)

    def geometry(self, location_id, stored=False):
        path = f"map/locations/{_quoted(location_id)}/geometry/"
        return self._get(path, models.Geometry.parse, stored)

    def moving_place(self, location_id):
        """Where a "dynamiclocation" is now, as a Location, or None. It
        is where a person is: never stored."""
        answer = self._ask("GET", f"map/positions/{_quoted(location_id)}/")
        return _parsed(_available, answer)

    def updates(self):
        """Also renews the cookie for the tiles."""
        answer = self._ask("GET", "updates/fetch/", timeout=UPDATES_TIMEOUT)
        self._tile_access.store(header(answer, "Set-Cookie"))
        return _parsed(models.Updates.parse, answer)

    def tile(self, url, stored=False, *, cancellable=None):
        """The picture at `url` as bytes, from the disk if the server
        confirmed it lately, else asked for with the access cookie. The
        base of `url` is tile_base()."""
        known = self._tiles.stored(url, max_age=None if stored else TILE_MAX_AGE)
        if known is not None or stored:
            return known
        return self.tile_reply(url, renew=True, cancellable=cancellable).value

    def tile_reply(self, url, renew=False, *, cancellable=None):
        """The `fetch` of the map widget: like tile(), as a Reply that tells
        whether the server confirmed the picture (`live`). `renew`: the map
        changed, ask even if the copy was confirmed lately."""
        if not renew:
            known = self._tiles.stored(url, max_age=TILE_MAX_AGE)
            if known is not None:
                return Reply(known, True)
        headers = self._tile_access.headers(url)
        return self._tiles.get(url, headers, cancellable=cancellable)

    def has_tile(self, url, max_age):
        """Whether the picture is on disk and was confirmed less than
        `max_age` seconds ago."""
        return self._tiles.stored(url, max_age=max_age) is not None

    def tile_base(self, settings):
        base = settings.tile_server or f"{self.server}/map/"
        return base if base.endswith("/") else f"{base}/"

    # Routes

    def route_options(self, stored=False):
        """The server's defaults."""
        return self._get("routing/options/", route.RouteOptions.parse, stored)

    def route(self, origin, destination, options=None):
        """A Route or NoRoute. Both ends are a Location, its id or a
        custom_id(). NotFound when the server no longer knows one,
        Refused when it does not take the options."""
        body = {"origin": _route_end(origin), "destination": _route_end(destination)}
        if options is not None:
            body["options_override"] = options.to_json()
        try:
            answer = self._ask("POST", "routing/route/", body, timeout=ROUTE_TIMEOUT)
        except errors.Refused as error:
            if error.status != 422:
                raise
            if options is not None:
                # The status does not tell what is wrong: try without.
                self.route(origin, destination)
                raise errors.Refused("The server does not take the route options", 422) from None
            raise errors.NotFound("Start or destination is unknown", 422) from None
        return _parsed(route.parse_answer, answer)

    # Position

    def locate(self, peers):
        """The Position for the WifiPeers, or None if the server cannot
        tell. Gets a session key on the first call."""
        body = {"wifi_peers": [peer.to_json() for peer in peers], "ibeacon_peers": []}
        ask = partial(self._ask, "POST", "positioning/locate/", body)
        key = self._session.get()
        try:
            answer = ask(key=key)
        except errors.Refused as error:
            if error.status != 401:
                raise
            answer = ask(key=self._session.get(refused=key))
        return _parsed(position.Position.parse, answer)

    def wifi_names(self, stored=False):
        """The names of the networks the server finds positions with,
        empty if it does not say. From the web page: ask once.
        ServerError if that is not the map's page."""
        url = f"{self.server}/"
        key = f"wifi-names {url}"
        if stored:
            entry = self._data.cache.get(key)
            return None if entry is None else tuple(json.loads(entry.body))
        answer = self._data.request("GET", url, page=True)
        names = parsed(page.wifi_names, answer.body)
        self._data.cache.put(key, json.dumps(names).encode(), "")
        return names

    # Other addresses

    def document(self, url, parse, stored=False):
        """What `parse` makes of the JSON at another address than the
        server's (the schedule), kept on disk like the server's answers.
        No key and no language go there."""
        headers = {"Accept": "application/json"}
        if stored:
            return self._data.stored(url, headers, parse=_json(parse))
        return self._data.get(url, headers, parse=_json(parse), timeout=DOCUMENT_TIMEOUT).value

    # Requests

    def _new_session(self):
        """Asked for without a key, or the server refuses."""
        return _parsed(lambda data: data["key"], self._ask("GET", "auth/session/", key=None))

    def _url(self, path):
        return f"{self.server}/api/v2/{path}"

    def _headers(self, key="anonymous"):
        headers = {"Accept": "application/json", "Accept-Language": self.language}
        if key is not None:
            headers["X-API-Key"] = key
        return headers

    def _get(self, path, parse, stored):
        """Points on the map can be where the user is: not stored."""
        if path.startswith("map/locations/c:"):
            return None if stored else _parsed(parse, self._ask("GET", path))
        ask = self._data.stored if stored else self._data.get
        found = ask(self._url(path), self._headers(), parse=_json(parse))
        return found if stored else found.value

    def _ask(self, method, path, body=None, *, key="anonymous", **options):
        data = None if body is None else json.dumps(body).encode()
        return self._data.request(method, self._url(path), self._headers(key), data, **options)


def system_language():
    """For Accept-Language, e.g. "de"; servers have titles per language,
    not per region."""
    name = GLib.get_language_names()[0].split("_")[0].split(".")[0].lower()
    return name if name.isalpha() and name not in ("c", "posix") else "en"


def _json(parse):
    return lambda body: parse(json.loads(body))


def _parsed(parse, response):
    """A value of an answer that is not stored."""
    return parsed(_json(parse), response.body)


def _bounds(data):
    return models.Bounds.parse(data["bounds"])


def _available(data):
    return models.Location.parse(data) if data["available"] else None


def _quoted(location_id):
    return quote(str(location_id), safe=":")


def _location_path(id_or_slug):
    text = str(id_or_slug)
    by_id = text.isdecimal() or text.startswith("c:")
    return f"map/locations/{'' if by_id else 'by-slug/'}{_quoted(text)}/"


def _route_end(place):
    """The API takes numbers and points, no slugs."""
    if isinstance(place, models.Location):
        place = place.id
    if isinstance(place, int) or place.startswith("c:"):
        return place
    return int(place)
