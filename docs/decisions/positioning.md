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
  `--system-talk-name=org.freedesktop.NetworkManager` with the slice
  that uses it, not before.
- Off by default. The first tap on the locate button explains what is
  sent to which server and asks once; the preferences can turn it off.
- Only networks of the event are sent, only while the map is visible and
  locating is on, at most every 30 seconds.
- Scans, positions and the session key are never logged or stored.
- Without NetworkManager, permission or position the app says so and
  offers to choose the start on the map.

# Open

The names of the event's networks are only in the web page
(`data-ssids`). Read them from there once per map version; without them
send only the network the device is connected to.
