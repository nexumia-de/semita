---
type: Reference
title: Actions from outside
description: The app.* actions that open a place, a route or a search in the running app, for scripts, keyboard shortcuts and the release screenshots.
tags: [actions, dbus, screenshots]
resource: ../semita/commands.py
generated: { by: claude-code/2.1.358, at: 2026-12-28T04:30:00Z }
---

The window's actions are not on D-Bus, those of the application are. They
wait until the places of the server are known.

| Action | Parameter | Does |
|---|---|---|
| `search` | text | opens the search with it |
| `show-place` | place | shows it on the map |
| `categories` | – | opens the page that lists the categories |
| `show-categories` | list of categories | filters the map by them; an empty list clears the filter |
| `schedule` | place or `''` | opens the timeline of the place, or of the whole event |
| `show-route` | (start, destination) | asks for the route and shows it |
| `show-route-steps` | – | opens the steps of the route, also of one still asked for |
| `locate` | – | like the locate button, with the same question for consent |
| `preferences` | – | opens the preferences |

A place is the last part of its web address (`…/l/c3cat/`) or its number.
A category is named like a place. With the app running:

```sh
gapplication action de.nexumia.Semita show-place "'c3cat'"
```

```sh
gapplication action de.nexumia.Semita show-categories "['wc', 'food']"
```
