---
type: Reference
title: Map widget
description: Public API of the package semita/map/, which file does what, gestures, tile loading and caches, and what was tested how.
tags: [map, tiles, widget, gestures, cache]
generated: { by: claude-code/2.1.358, at: 2026-12-28T03:00:00Z }
sources:
  - id: web
    resource: https://github.com/c3nav/c3nav/blob/2d51d31/src/c3nav/site/static/site/js/c3nav.js
    title: c3nav web client, commit 2d51d31 (init_map, labels, route lines)
---

`semita/map/` shows one level of a map with everything on top of it.
Why it is an own widget: [decision](decisions/own-tile-widget.md).

# API

Everything is in metres with y up; bounds are `(left, bottom, right,
top)`. Import from `semita.map`.

```python
view = MapView(
    tile_base=client.tile_base(settings), fetch=client.tile_reply,
    bounds=…, initial_bounds=…, levels=[Level(id, short_label, title, altitude)],
    initial_level=2, theme=0,
)
overlay.set_child(view); overlay.add_overlay(FloorSwitcher(view))
```

| Call | Effect |
|---|---|
| `level`, `set_level(id)` | Shown main level; the place stays |
| `view` | Current `Viewport`: `x`, `y`, `zoom`, `area`, `to_map()`, `to_widget()` |
| `centre_on(x, y, level=None, zoom=None)` | Flies there, also before the map is shown |
| `follow(x, y, level, zoom=None)` | The same for a place that moves; does not emit `moved` |
| `fit(bounds, level=None)` | Flies to an area |
| `reveal(x, y)` | Moves just as far as needed to show a pin there |
| `set_insets(top, right, bottom, left)` | Pixels a sheet covers; the next `centre_on` and `fit` avoid them |
| `set_markers([Marker(level, x, y, kind)])` | `PLACE`, `ORIGIN`, `DESTINATION` |
| `set_spots([Spot(level, x, y, icon)])` | Many places at once as discs with a symbolic icon (None or unknown: a plain dot); names give way to them |
| `set_highlight(level, geojson)`, `set_highlight()` | Outline of a place, or none |
| `set_route([RouteLine(level, points, dashed, link)])` | A tap on a line with `link` opens that level |
| `set_position(Position(level, x, y, accuracy))`, `None` | Own position |
| `set_labels([Label(level, x, y, text, font_size, min_zoom, max_zoom)])` | Names, `effective_label_settings` fit as they are |
| `reload()` | `last_map_update` changed: ask for the tiles again, past the client's cache |
| `retry_now()` | The network is back: ask for failed tiles at once |

Signals: `tapped(x, y, level)`, `long-pressed(x, y, level)` (also the
secondary mouse button), `level-changed(level)`, `moved()`: the user or the
app went elsewhere, by anything but `follow()` and zooming.

`FloorSwitcher.mark(levels, why)` puts a dot on the buttons of these
levels and `why` into their tooltip and accessible name.

`fetch(url, renew)` is called in up to four worker threads and may block.
It owns headers, cookies, `ETag`, the copies on disk and the pause for a
server that does not answer ([client](api-client.md#cache)). It returns a
`Reply`: with `live` False the picture is an old copy, shown but asked for
again. `renew` asks past copies confirmed lately. An exception with
`status` 404 means that there is no such tile; any other one is retried.

A map taken out of the window is freed with its textures: nothing inside
it holds it, all handlers go through `weak_ref()`
([closed pages](../../phosh-toolkit/docs/closed-pages.md)).

# Files

| File | Job |
|---|---|
| `tiles.py` | How the server cuts tiles; **everything not verified with real tiles** ([tiles](tiles.md)) |
| `viewport.py` | Metres to pixels, zoom around a point, limits, flights |
| `loader.py` | Threads, retries, textures in memory |
| `overlays.py`, `label_choice.py` | Overlay data, line clipping, which names fit |
| `tile_layer.py`, `overlay_layer.py`, `spot_layer.py`, `label_layer.py`, `drawing.py` | Drawing |
| `gestures.py`, `motion.py` | Input; flights and coasting |
| `view.py`, `floor_switcher.py` | The widgets |

The files of the first four rows do not use GTK.

# Behaviour

- **Zoom** goes from the whole map (at least -2) to 6. Tiles are one
  zoom finer on screens with scale 2 and more. Tile edges are rounded to
  device pixels, so seams cannot appear at fractional zooms.
- **First view:** fitted again after a resize until the map is moved.
- **Loading:** the coarsest tiles first, then from the middle outwards.
  A missing tile shows the coarser or finer ones that are there; for one
  that fails the next coarser one is asked for, which may be stored. Tiles
  that left the view are not asked for; a request on its way finishes and
  is kept.
- **Failures:** a tile waits 2, 4, 8 … 30 s, also one shown from an old
  copy. Sparing the server is the client's job: its pause of up to 60 s
  answers these tries without a request.
- **Cache:** 250 textures (about 65 MB). The disk is the client's.
- **Names** follow the web client's order.[^web] The choice does not
  depend on the visible part, so names do not flicker during a drag.
- **Route lines** are clipped to the view before drawing: a whole route
  at zoom 6 would be a path of 25 000 pixels.

# Gestures

Drag with coasting, pinch, double tap, long press, wheel, touchpad
(scroll pans, with Ctrl it zooms), arrows, plus and minus. A single tap
waits 250 ms for a second one.

The drag gesture must **not claim** its touch and must **not be grouped**
with the pinch: with GTK 4.14 the pinch then never gets its
`scale-changed` when the second finger comes after the first. So a tap is
told apart by a flag (`_is_tap`). Consequence: on a page that is pushed
onto the navigation view, a horizontal drag would also start the back
swipe; the map belongs on the first page.

# Tested

- In the tests: arithmetic, loader, caches, choice of names, clipping,
  and the widget in a window under Xvfb.
- Once by hand on 2026-12-28 (GTK 4.14): real mouse and key events with
  `xdotool`; real touch (tap, double tap, drag, pinch around the fingers,
  going on with one finger, long press) in a headless Mutter 46 through
  its remote-desktop D-Bus API. 400 names and a route took 1 ms per frame
  while dragging and 6 ms while zooming in Python, without the GPU's part.
- **Not tested:** real tiles; speed and feel on the phone; touchpads.

[^web]: c3nav web client, commit 2d51d31 (init_map, labels, route lines)
