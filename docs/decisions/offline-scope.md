---
type: Decision Record
title: Offline: places and tiles, not routes
description: What works without network: saved locations, levels and tiles; routes and position need the server.
tags: [decision, offline, cache]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
---

# Status

Accepted (2026-12-28).

# Decision

- Kept on the device per server and language: settings, bounds, levels,
  locations and every tile that was seen, each with its `ETag`. The app
  starts from these files at once and revalidates in the background.
- A button in the preferences downloads the tiles of the main levels up
  to a middle zoom, one after the other, with size and cancel
  ([how](offline-download.md)). No
  automatic mass download: the server belongs to volunteers.
- Tiles have a size limit; the longest unused go first.
- Routes are online only. The server computes them from data it does not
  publish. The last route stays readable while the app runs.
- Without network an `AdwBanner` says so; search and map keep working.

# Alternative

Computing routes on the device from `mapdata/`: the graph is not in the
public API, and own routes would ignore closed doors and new rules.
