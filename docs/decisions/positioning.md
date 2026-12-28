---
type: Decision Record
title: Position from NetworkManager's Wi-Fi scan, opt-in
description: How the app finds the own position indoors, what it sends and why it is off until the user turns it on.
tags: [decision, positioning, privacy, wifi]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
---

# Status

Accepted (2026-12-28). Not tried at an event yet.

# Context

GPS does not work indoors, and the location portal answers from GPS, cell
or a public Wi-Fi database that does not know the event's access points.
c3nav finds the position from a list of access points and signal
strengths.

# Decision

- Scan through NetworkManager's D-Bus interface
  ([values and conversion](../positioning.md)); the Flatpak gets
  `--system-talk-name=org.freedesktop.NetworkManager`.
- Off by default. The first tap on the locate button explains what is
  sent to which server and asks once; the preferences can turn it off.
  The answer counts for one server: another one gets nothing until the
  user agrees again.
- Only networks of the event are sent, only while the map is visible and
  locating is on: every 8 seconds while the user moves, every 30 while
  the position stays the same, up to 60 without one. At first every 30
  was planned; for somebody walking that is 45 m, too far to follow a
  route. 8 is what NetworkManager allows while connected, and twice the
  4 seconds the web client keeps between two questions.
- The names of the event's networks come from the web page
  (`data-ssids`), once per run of the app, and are kept on disk. Without
  them nothing is sent; the connected network is no substitute, as it may
  be the one at home ([behaviour](../positioning.md#privacy)).
- Scans, positions and the session key are never logged or stored, nor a
  map view that shows a position ([rule](../ui-structure.md#own-position)).
- Without NetworkManager, permission or position the app says so and
  offers to choose the start on the map.
