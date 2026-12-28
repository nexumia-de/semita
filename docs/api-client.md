---
type: Concept
title: API client
description: The package semita/api - modules, calls, the threading rule, cache, errors, pauses, session key and tile cookie, and the search index.
tags: [api, cache, threads, search, http, python]
resource: ../semita/api/
generated: { by: claude-code/2.1.358, at: 2026-12-28T03:30:00Z }
---

`semita/api/` is the only code that talks to the server. No GTK. Facts
about the server: [c3nav API](c3nav-api.md), [tiles](tiles.md),
[routes](routing.md), [position](positioning.md).

# Threading

**Every method of `Client` blocks**: never call one on the main loop.
Two ways, both answer on the main loop:

```python
follow(client.levels, self._on_levels)  # (value, error, final)
tasks.run(client.route, self._on_route, start, end)  # (value, error)
```

- `follow` shows the copy on disk at once, then asks the server; the
  second call gets the same object when nothing changed (`value is
  self._levels`). Pass arguments with `functools.partial`.
- `tasks` is `phosh_toolkit.tasks`; it has six workers for the whole app.
  Many tiles at a time need workers of their own. `Client` may be used
  from any thread.
- Nothing here polls. Whoever repeats a request stops while the window
  is hidden.

# Calls of `Client(server, language=None)`

| Call | Gives |
|---|---|
| `settings()`, `bounds()`, `levels()` | `Settings`, `Bounds`, `[Level]` by altitude |
| `locations(searchable=False)` | `[Location]`; `searchable=True` for `SearchIndex` |
| `location(id_or_slug)`, `details(id)`, `geometry(id)` | `Location`, `Details`, `Geometry` or None |
| `moving_place(id)` | `Location` or None, never stored |
| `route_options()` | `RouteOptions`, the server's defaults |
| `route(origin, destination, options=None)` | `Route` or `NoRoute(message)` |
| `locate([WifiPeer])` | `Position` or None |
| `wifi_names(stored=False)` | names of the networks for positions, from the web page; `()` if it has none, `ServerError` if it is another page; `stored`: the last answer from disk, or None |
| `document(url, parse)` | what `parse` makes of the JSON at another address (the [schedule](schedule.md)); no key and no language are sent |
| `updates()` | `Updates`; renews the tile cookie |
| `tile(url, stored=False, cancellable=None)` | `bytes` |
| `tile_reply(url, renew=False)` | `Reply(value, live)`: the `fetch` of the map widget; `renew` asks although the copy was confirmed lately |
| `tile_base(settings)`, `tile_cache` | base URL; `size()` and `clear()` of the tiles |
| `has_tile(url, max_age)`, `caches`, `folder` | for the [offline map](offline-maps.md) |
| `online`, `retry_now()` | last contact; end a pause after errors |

- The reading calls take `stored=True`: only the disk, None without a copy.
- `route` takes a `Location`, an id or `models.custom_id(level, x, y)`.
- `RouteOptions.with_choice(field.name, choice)` applies a choice of
  `Route.form`.
- `SearchIndex(locations).search(text, limit=50)`: ranking of the web
  client, compared with its code on the live list of 1032 places. Two
  differences, wanted: an emoji counts as one character, and a space
  before a title does not matter. A search takes about 1 ms on a
  cloud machine.
- Another server or language is a new `Client`.

# Modules

| Module | Job |
|---|---|
| `client` | the calls above, paths and headers |
| `follow` | copy first, then the server |
| `fetch` | `Fetcher`: GET with `ETag`, copy, pause; also for other URLs: `fetch(url, headers) -> bytes` |
| `cache`, `backoff` | `DiskCache`; pauses per origin |
| `access` | session key, tile cookie |
| `models`, `route`, `position` | typed answers |
| `page` | what only the web page tells |
| `search`, `address`, `errors` | index; server address and its folder; errors |

HTTP itself, threads, address check and the cache folder come from
`phosh_toolkit` (`http`, `tasks`, `route`, `settings`).

# Cache

`$XDG_CACHE_HOME/semita/<host>/data` (30 MB) and `…/tiles` (300 MB), the
longest unused files go first. Keys hold the language and the URL. Files
are written to a temporary name and renamed; checksum wrong or content
unreadable: deleted. An answer the app cannot read never replaces a copy.

Everything is confirmed with the server on each call, except tiles: ten
minutes without asking. Never stored: points on the map (they can be
where the user is), moving places, positions, routes, keys and cookies.

# Errors

All are `ApiError` with a `kind`: `Offline` (also TLS errors and the
login page of a Wi-Fi), `ServerError` (5xx, 429, unreadable), `NotFound`,
`Refused`, `Cancelled`. `Offline` and `ServerError` are raised by the
stored calls only without a copy; `client.online` then tells the banner.
No route is a result, an unknown start or destination is `NotFound`,
refused options are `Refused` (a second request without them tells).

From the second failure in a row on, reads and tiles leave the origin
alone for 2 s, doubling up to 60 s; after a `429` from the first on. Routes, positions and single points
are asked for by the user and go out anyway.

# Keys

`anonymous` for everything but `locate()`, which gets a session key on
demand and a new one once after a `401`. The tile cookie is renewed
before a tile request when it has run out, and sent only to its domain
over https; if that fails or the server deletes it (no access rights)
tiles load without it and it is tried again after 30 s. The mechanism was tried with the live server; the tile host
itself was blocked ([tiles](tiles.md)).
