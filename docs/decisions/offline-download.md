---
type: Decision Record
title: Offline download: one tile after the other, only where places are
description: Why the app loads about 800 single tiles slowly instead of a package, and how it keeps the load on the server small.
tags: [decision, offline, tiles, server]
generated: { by: claude-code/2.1.358, at: 2026-12-28T08:00:00Z }
sources:
  - id: server
    resource: https://github.com/c3nav/c3nav/blob/2d51d31/src/c3nav/mapdata/views.py
    title: c3nav server source, commit 2d51d31, get_cache_package() and tile()
  - id: live
    resource: https://40c3.c3nav.de/api/v2/mapdata/levels/
    title: Levels, bounds and locations of 40c3.c3nav.de and 39c3.c3nav.de, counted on 2026-12-28
---

# Status

Accepted (2026-12-28).

# Context

The server runs an event and belongs to volunteers. Every tile it has not
drawn yet costs it rendering time. It has a package (`map/cache/package.tar…`)
for its own tile servers, but that is data for the renderer, not pictures,
and is only given out with the secret of a tile server:[^server] not for
apps.

# Decision

- Only when the user asks, with number, size and time shown before.
- **One request at a time and 200 ms of rest after each**, so at most
  five a second and usually about three.
- Main levels only, zoom -2 to **3** (8 pixels per metre), and per level
  only the box around its known places: 788 tiles for 40C3 and 436 for
  39C3.[^live] The whole bounds would be 4585 and 11 346.
- **1500 tiles at most**; a larger venue is stored one zoom coarser, and a
  map that has too many even at -2 is refused.
- The tiles go through the client: `ETag`, cookie, pause after errors.
  After three more tries (5, 15 and 45 s later) the download stops.
- Going on later passes over every tile the server confirmed since the
  download began, unless `last_map_update` changed. An update asks for all
  of them, mostly answered by an empty `304`.
- Nothing downloads or updates by itself.

# Alternatives

- Two or four at a time: a few minutes faster for one person, but
  thousands of visitors have the same idea on the first day.
- Zoom 4: 1859 more tiles for 40C3 for names the app draws itself.
