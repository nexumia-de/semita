---
type: Decision Record
title: Demo venue
description: The demo mode and the release screenshots show an invented building instead of recorded answers of a real event's server.
tags: [screenshots, demo, licensing, release]
generated: { by: claude-code/2.1.358, at: 2026-12-28T04:30:00Z }
---

# Decision

`SEMITA_DEMO` serves an invented venue: `tests/demo_venue.py` (rooms,
groups, one route), `tests/demo_server.py` (answers in the shape of the
recorded ones), `tests/floor_plan.py` (tiles). The app calls its server
`map.example.org`.

# Why

- Store pictures are published for good. The events state no licence for
  their map data ([API](../c3nav-api.md#licence-and-attribution)).
- Real room names on a drawing that is not the real plan would mislead.
- The recorded extracts hold 17 places, too few for a search or a map
  worth looking at.
- No network and no clock: the pictures only change when the app does.

The tests keep using the recorded answers: they check what the real
server sends.
