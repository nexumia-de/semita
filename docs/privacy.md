---
type: Concept
title: Privacy
description: What the map server and others learn from the app and when, what is stored on the device and where, and why the Flatpak has each permission.
tags: [privacy, permissions, storage, flatpak]
generated: { by: claude-code/2.1.358, at: 2026-12-28T23:30:00Z }
---

# What leaves the device

To the chosen map server, over https, with the app's name and version as
`User-Agent` and the system's language:

| Request | When |
|---|---|
| settings, bounds, levels, places, last change | at the start, on "Try Again", when the network is back, when the app is opened again after two minutes |
| map tiles | for the visible part of a level, also stored ones after ten minutes; all of them during the offline download |
| details, outline or position of a place | when it is chosen or opened |
| a point (`c:<level>:<x>:<y>`) | when the map is tapped away from a named place, or held |
| start, destination and options of a route | when a route is asked for; "My Position" is sent as a point |
| the event's Wi-Fi names (its web page), a session key without an account, the scan | only with consent for this server, while the map is visible ([position](positioning.md#privacy)) |

The tile server gets the access cookie of c3nav
([tiles](tiles.md#access-cookie)); it names no person.

To the host of the event's schedule (40C3: `api.events.ccc.de`), with the
same `User-Agent` and nothing else: one request for the
[schedule](schedule.md) each time the map is read, for maps the app knows
a schedule of. It does not learn which events or places are looked at or
marked.

To GitHub: only what the user sends with "Report a Problem"
([feedback](../../phosh-toolkit/docs/feedback.md)). Links open in the
browser, also the web page of an event. Nothing else is contacted.

Never sent: the text typed into the search, Wi-Fi networks that are not
the event's.

# What is stored

In the Flatpak below `~/.var/app/de.nexumia.Semita/`:

| Where | What |
|---|---|
| `cache/semita/<server>/` | answers and tiles; "Delete Offline Data" empties it |
| `cache/semita/<server>/offline.json` | when the last offline download ran and how far it came; "Delete Offline Data" resets it |
| `data/semita/<server>/state.json` | last view, the last 8 places, route options, consent, ids of the favourite events ([kept per server](ui-structure.md#kept-per-server)) |
| `data/de.nexumia.Semita/whats-new.json` | the version last used, for "What's New" |
| `config/semita/settings.json` | style and server |
| the keyring | a GitHub token, only if the user enters one to report problems |

Never stored or logged: scans, positions, points on the map, session
keys, moving places.

# Flatpak permissions

| Permission | For |
|---|---|
| `--share=network` | the map server |
| `--socket=wayland`, `--socket=fallback-x11`, `--share=ipc` | the window (`ipc` for X11 only) |
| `--device=dri` | drawing the map with the graphics chip |
| `--system-talk-name=org.freedesktop.NetworkManager` | the access points, [why no portal](positioning.md#permission) |

No access to files. The keyring is reached through the Secret portal.
`tests/test_metadata.py` fails when the list changes.
