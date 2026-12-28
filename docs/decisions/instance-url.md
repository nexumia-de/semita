---
type: Decision Record
title: The server is a setting, 40C3 by default
description: The app works with any c3nav instance; its address is a preference and everything event-specific comes from the server.
tags: [decision, instance, settings]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
---

# Status

Accepted (2026-12-28).

# Decision

- The preferences hold the server address, `https://40c3.c3nav.de` by
  default. Only `https` (plain `http` for `localhost`, for development).
- Nothing about an event is built in: levels, bounds, start view, tile
  base URL, route options and categories come from the
  [API](../c3nav-api.md), the tile base only from `tile_server`.
- Settings that belong to one server (last view, route options, theme,
  names of the event's Wi-Fi) and the cache are kept per server.
- An address is checked with `map/settings/` and `map/bounds/` before it is
  saved. The preferences suggest 40C3 and 39C3; choosing the default saves
  nothing, so that a release can change it.

# Consequences

The next event needs no release, only a changed address; a release can
change the default. The instance of a past event may disappear; its cache
keeps working offline.
