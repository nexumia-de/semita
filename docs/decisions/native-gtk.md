---
type: Decision Record
title: Native GTK app instead of a web wrapper
description: Why the app draws the map and lists itself instead of showing c3nav's web page in a web view.
tags: [decision, gtk, architecture]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
---

# Status

Accepted (2026-12-28).

# Context

c3nav has a complete web client. A window with WebKitGTK around it would
be done in a day.

# Decision

GTK 4 and libadwaita in Python (PyGObject), talking to the
[API](../c3nav-api.md) directly.

- Offline: at an event the network fails when everybody needs it. Saved
  places and tiles only work in an app that owns its data
  ([offline](offline-scope.md)).
- Position: the web page only gets Wi-Fi scans from c3nav's Android app
  ([positioning](positioning.md)).
- Phone use: swipe back, bottom bar, system style and short start time on
  a phone with little memory; a browser already offers the web page.

# Consequences

Overlays, quests, the editor and accounts are not rebuilt; the app links
to the server's page for them.
