---
type: Reference
title: Map tiles
description: URL scheme, zoom range, size and tile arithmetic of c3nav's map tiles, the access cookie, and what is not verified against real tiles yet.
tags: [tiles, map, geometry, cache]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
sources:
  - id: server
    resource: https://github.com/c3nav/c3nav/tree/2d51d31
    title: c3nav server source, commit 2d51d31 (the version 40c3.c3nav.de reports on /about/)
  - id: live
    resource: https://40c3.c3nav.de/api/v2/openapi.json
    title: Live API of 40c3.c3nav.de, requests on 2026-12-28
---

**Not verified with real tiles.** `tiles.40c3.c3nav.de` was blocked in
the development environment on 2026-12-28 (proxy `403`), and the main
host only answers `400 use https://tiles.40c3.c3nav.de/ instead of
/map/`. Everything here comes from the server source and the web
client;[^server] scale and axis direction were also checked with a
preview image (below). Verify with real tiles before the first release.
The app keeps all of it (numbering, sizes, zoom range, URL) in one
module, `semita/map/tiles.py`; correct it there.

# URL

```
<tile base><level id>/<zoom>/<x>/<y>/<theme>.png
```

- The base is `tile_server` of `map/settings/`, with its trailing slash
  (`https://tiles.40c3.c3nav.de/`). Never derive it from the instance's
  host name. Only when it is null: `<instance>/map/`.
- `.webp` and `.png` hold the same picture. The app asks for PNG:
  `Gdk.Texture` decodes it without an extra loader.
- Theme `0` is the default, `-1` the default without background.
- Only main levels are worth asking for; lower and intermediate levels
  are already drawn into them.

# Arithmetic

Zoom goes from **-2 to 5**, whole numbers. At zoom `z` one metre is
`2^z` pixels and a tile covers `s = 256 / 2^z` metres (1024 m at -2, 8 m
at 5). With map coordinates in metres, y up:

```
x = floor(mx / s)          left   = x * s
y = floor(-my / s)         top    = -y * s     (largest map y of the tile)
                           right  = left + s
                           bottom = top - s
```

`y` is negative for places with a positive map y. Example: x 430, y 270
at zoom 0 is tile `1/-2`, which covers x 256…512 and y 256…512.

- Images are expected to be **257×257 px**: the server adds one pixel at
  the right and at the bottom so that neighbours overlap. Draw each tile
  257/256 of its size from its top left corner, or accept seams. A tile
  without content may be a tiny 256×256 PNG of one colour.
- Beyond zoom 5 the web client scales zoom 5 tiles (up to 6). For a
  screen with scale 3 use the tiles of the next higher zoom.
- Tiles outside `map/bounds/`, unknown levels, themes and zooms: `404`
  with a text body.

# Access cookie

`updates/fetch/` sets `c3nav_tile_access` (`HttpOnly`, for the event's
domain and its subdomains, valid **60 seconds**). The tile server uses it
to draw areas with restricted access, including those that are public to
everyone. Without the cookie tiles still load, but such areas look
blank. So keep a cookie jar shared by API and tiles and call
`updates/fetch/` before loading tiles when the cookie has run out. For
someone without any access rights the server deletes it instead (empty
value, `Max-Age=0`).

# Cache

`ETag` with `Cache-Control: no-cache`, `304` when unchanged. The tag
depends on the last change inside the tile, so most tiles stay valid when
the map changes. While the server cannot reach its upstream it answers
`304` for any tag.

# Check with a preview image

`https://40c3.c3nav.de/map/preview/l/ha1.png` (1199×631 px) draws Hall
A1 with an outline. Its bounds are 195…334 × 155…306 m; by the source the
picture shows 3.92 px per metre around their centre. The outline was
found at x 330…874 and y 19…608 px: 139 m and 150 m, centred. The
restroom at y 299 lies at its upper end, so y points up. This confirms
units and axes, not the numbering of tiles.

[^server]: c3nav server source, commit 2d51d31
