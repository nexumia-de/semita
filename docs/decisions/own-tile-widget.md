---
type: Decision Record
title: Own tile widget instead of libshumate
description: c3nav's tiles use a flat metre grid with negative zoom levels and rows; libshumate only knows Mercator, so the map is a small own widget.
tags: [decision, map, tiles, libshumate]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
sources:
  - id: shumate
    resource: https://gitlab.gnome.org/GNOME/libshumate
    title: libshumate headers (shumate-map-source.h, checked in 1.2.beta)
---

# Status

Accepted (2026-12-28).

# Context

The sibling apps use libshumate, packaged in phosh-toolkit. c3nav's
[tiles](../tiles.md) differ from what it expects:

| | c3nav | libshumate |
|---|---|---|
| Projection | flat, metres | `SHUMATE_MAP_PROJECTION_MERCATOR`, "currently the only supported projection"[^shumate] |
| Position | `x`, `y` in metres | latitude and longitude |
| Zoom | -2…5 | unsigned, 0 is the whole world |
| Tile rows | negative for positive y | 0…2^zoom - 1 |
| Tile image | 257 px for 256 | square tiles without overlap |

Using it would mean inventing a place on Earth at zoom 15 to 22, bending
every point, outline and radius through the Mercator formula and back,
and renumbering tiles, all to reuse scrolling and pinching.

# Decision

One own `GtkWidget` that draws textures in `do_snapshot()` with
`GtkGestureDrag`, `GtkGestureZoom`, a scroll controller and an
`AdwAnimation` for flying to a place. The arithmetic is a module without
GTK, tested alone.

# Consequences

- No further Flatpak module.
- Kinetic scrolling, keyboard control and accessible labels are our work.
- Labels, route, pins and position are drawn in the same metre
  coordinates the API uses.

[^shumate]: libshumate headers (shumate-map-source.h, checked in 1.2.beta)
