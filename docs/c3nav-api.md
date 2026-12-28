---
type: Reference
title: c3nav API
description: The endpoints of a c3nav server the app needs, with request and answer shapes, authentication, caching, errors and what is known about the licence of the map data.
tags: [api, c3nav, http, cache, licensing]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
sources:
  - id: server
    resource: https://github.com/c3nav/c3nav/tree/2d51d31
    title: c3nav server source, commit 2d51d31 (the version 40c3.c3nav.de reports on /about/)
  - id: live
    resource: https://40c3.c3nav.de/api/v2/openapi.json
    title: Live API of 40c3.c3nav.de, requests on 2026-12-28
---

Observed on `https://40c3.c3nav.de/api/v2/` on 2026-12-28 with the key
`anonymous`; `39c3.c3nav.de` has the same 95 paths and the same shapes for
settings, bounds, updates and status.[^live] Recorded answers:
[`tests/fixtures/40c3/`](../tests/fixtures/40c3/). Paths below are
relative to `/api/v2/` and **end with a slash**. Further concepts:
[tiles](tiles.md), [routes](routing.md), [position](positioning.md).

# Authentication

| Key in `X-API-Key` | Allows |
|---|---|
| `anonymous` | every `GET` below and `POST routing/route/` |
| `session:<id>` | also `POST positioning/locate/` |
| `secret:<…>` | made by a user in their account; not needed |

- No key: `401 {"detail": "Invalid API key."}`.
- `GET auth/session/` is called **without** `X-API-Key` (with one it
  answers `422`) and gives `{"key": "session:…"}` plus the cookie
  `c3nav_session` (14 days). `auth/status/` then says
  `{"key_type": "session", "readonly": false, "scopes": ["write"]}`.
- The key contains the session id: it is a credential, never log it.

# Endpoints

| Request | Answer | Fixture |
|---|---|---|
| `GET map/settings/` | `initial_bounds`, `initial_level` (level id or null), `grid` or null, `tile_server` (base URL or null) | `settings` |
| `GET map/bounds/` | `{"bounds": [[minx, miny], [maxx, maxy]]}` | `bounds` |
| `GET mapdata/levels/` | list of levels | `levels` |
| `GET map/locations/` | all visible locations, 1044 entries | `locations` |
| `GET map/locations/?searchable=true` | the 1032 of them for search, in the server's order of importance | `locations_searchable` |
| `GET map/locations/{id}/` | one location; `{id}` is a number or `c:<level index>:<x>:<y>` for a point on the map | `location_custom` |
| `GET map/locations/by-slug/{effective_slug}/` | same, by slug (`ha1`, `p:951`) | |
| `GET map/locations/{id}/display/` | `id`, `level`, `external_url`, `display` (rows for a details page), `geometry` | `location_display_274` |
| `GET map/locations/{id}/geometry/` | `id`, `level`, GeoJSON `geometry` | `location_geometry_274` |
| `GET map/positions/{id}/` | current place of a `dynamiclocation`, never cached; `available` false or true with the fields of a custom location | not recorded, it is where a person is |
| `GET map/legend/{theme}/` | `base`, `groups`, `obstacles`: `title`, `fill`, `border` | `legend_2` |
| `GET map/load/` | `{load group id: 0…1}`, was `{}` | |
| `GET mapdata/waytypes/` | way types with their title | `waytypes` |
| `GET updates/fetch/` | `last_site_update`, `last_map_update`, `user_data` | `updates_fetch` |
| `GET routing/options/`, `POST routing/route/` | [routes](routing.md) | |
| `POST positioning/locate/` | [position](positioning.md) | |

`GET routing/options/form/` answers `500` (server bug: it indexes the
list instead of the entry); `options_form` in every route answer has the
same content.

`external_url` of `display/` is null or `{"title": …, "url": …}`; a value
in `display` is a text, null, a place (`id`, `slug`, `title`,
`can_search`), a list of places or such a link. Assemblies have a link to
the Hub (id 1212 on 2026-12-28: "open in Hub").

# Coordinates and levels

- Everything is in metres in one flat system per event: x to the right,
  y **up**. A `point` is `[level id, x, y]`, `bounds` are
  `[[minx, miny], [maxx, maxy]]`, GeoJSON coordinates `[x, y]`.
- `map/projection/` gives the PROJ pipeline from WGS84 for this event;
  the app does not need it.
- Main levels have `on_top_of: null` and get a button; the others
  (stairs, landings) lie on a main level, appear in routes only and have
  no button. 40C3: `0` (id 2), `Z` (213), `1` (214), `2` (215), `3`
  (216), sorted by `base_altitude`.
- A level has `short_label` (button text) and `level_index`; the custom
  location id uses **`level_index`** (`c:0.5:…` for Level Z), tiles use
  the **id**.

# Locations

`locationtype` is `level`, `space`, `area`, `poi`, `locationgroup` or
`dynamiclocation`; answers for a point are `customlocation`. Common
fields: `id`, `slug` (or null), `effective_slug`, `title`, `subtitle`
(ready to show), `icon`/`effective_icon` (Material Symbols name or
null), `add_search` (more search words).

- `point` and `bounds` on spaces, areas and POIs (no `bounds` on POIs).
- `locationgroup` has `locations`, a list of ids, and no point: as a
  destination the server picks the best one of them.
  40C3 had 28 of them on 2026-12-28, all with members, from 1 to 548
  ("Assembly"); 13 have no icon. The subtitle starts with the kind of
  group ("WC Group", "Color group", "Franchise", "Tracker"). A member can
  be a `dynamiclocation`, which has no point in the list.
- `label_override` or `title` is the text on the map, with
  `effective_label_settings` (`min_zoom`, `max_zoom`, `font_size`); null
  means no label. The tiles contain no text.
- `grid_square` such as `17H-18H` fits the printed plan (`grid` in the
  settings).

**Search** in the web client: every typed word must occur in title,
subtitle, slug or `add_search`; sorted by words matched from the start of
the title, whole words, word starts, shorter title, server order
(`_locationinput_input` in `c3nav.js`).[^server]

# Cache

- `map/…` and `mapdata/…` send `ETag` and `Cache-Control: no-cache`:
  store and always revalidate with `If-None-Match`; unchanged data is an
  empty `304`. The tag holds format, language, map version and access
  rights, e.g. `"json:en:bhv_tqq9c1:35-44-47-89:0"`, so cache per
  language.
- `map/locations/` is 512 kB of JSON, 76 kB with gzip; a `304` instead
  needs no body. The web client asks every two minutes.
- `updates/fetch/` every 20 s in the web client. `last_map_update` can
  lag behind the map version in the `ETag`s. The call also renews the
  [tile cookie](tiles.md#access-cookie).
- No rate limit header and no limit in the source were seen. That is no
  permission: fetch on demand, back off after errors.
- `Accept-Language: de` gives German titles and subtitles.

# Errors

JSON `{"detail": …}`, a string or a list (field errors of `422`); `404`
for an unknown location, `403` for a key without the right. `500` and
`502` answers are HTML or plain text, not JSON.

# Themes

No API lists them. The web page embeds the public ones as JSON in
`<script id="c3nav-themes">`: on 40C3 `0` Default, `2` "40C3 Light", `3`
"40C3 Dark". The ids belong to one event, so an app cannot ship them.
Theme `0` always exists.

# Known only from the web page

The Wi-Fi names used for positioning, `data-ssids` of the page's
`<main>`: `40C3`, `40C3-open`, `40C3-legacy`.

# Licence and attribution

The server software is Apache-2.0. Neither the API, the map page, its
attribution line nor `/about/` states a licence or an attribution text
for the **map data**. The app therefore names c3nav and the server it
shows in the About dialog and next to the map, ships no map data, and
the recorded extracts for the tests are marked as such
(`LICENSES/LicenseRef-c3nav-map-data.txt`).

[^server]: c3nav server source, commit 2d51d31
[^live]: Live API of 40c3.c3nav.de, requests on 2026-12-28
