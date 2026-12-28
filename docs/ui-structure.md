---
type: Concept
title: Structure of the user interface
description: Which class does what between the API client and the map, how the bar below the map and the pushed pages work, what a tap means, what is remembered, and where position and preferences hook in.
tags: [ui, architecture, search, route, state]
generated: { by: claude-code/2.1.358, at: 2026-12-28T06:00:00Z }
sources:
  - id: web
    resource: https://github.com/c3nav/c3nav/blob/2d51d31/src/c3nav/site/static/site/js/c3nav.js
    title: c3nav web client, commit 2d51d31
---

# Layers

`semita/api/` (server) → `semita/venue/` (what is shown, no widgets) →
`semita/ui/` (widgets) → `semita/window.py` (puts them together).

| Module | Job |
|---|---|
| `venue/venue.py` | `Venue`: levels, places, pins, areas, what lies at a point, web links |
| `venue/loading.py` | `Loading`: five answers with `follow()`, a new `Venue` with each |
| `venue/itinerary.py` | `Itinerary`: a route as lines per level, steps, markers |
| `venue/facts.py` | which rows of the server's details are shown |
| `venue/state.py` | `StateFile`: what is kept per server |
| `ui/map_page.py`, `ui/map_setup.py` | `MapPage`, the first page; building the `MapView` |
| `ui/place_card.py`, `ui/route_card.py` | the bar below the map |
| `ui/places.py` | `Places`: taps, the chosen place, its outline and details |
| `ui/routes.py` | `Routes`: the ends, the request, the current step |
| `ui/search_page.py`, `details_page.py`, `plan_page.py`, `options_page.py`, `steps_page.py` | pushed pages |
| `ui/widgets.py`, `icons.py`, `texts.py` | shared parts; server icon names to symbolic icons; error texts |

Buttons use the window's actions (`win.route-to-here`, `win.next-step` …,
listed in `Window._add_actions`), so cards and pages know neither the
window nor each other.

# One bar, no bottom sheet

The bar below the map shows the chosen place, else the route, else the
search button (`Window.update_bar`). Everything longer is a pushed page.
`AdwBottomSheet` was not used: a drag on the map and one on a sheet above
it are hard to tell apart, a sheet has no back swipe, and the hosts that
run the tests have libadwaita 1.5 without it. The bar is not a bottom bar
of the `AdwToolbarView` either, since 1.5 gives those the height of
unwrapped text and cuts off the second line.

# What a tap means

1. A point of interest or a name shown at this zoom within 22 px (8 m at
   most).
2. Else the server is asked for the point: the smallest area there, else
   the room if its box is below 3000 m², else the point itself. In a hall
   the spot matters, not the hall.
3. Without network the smallest box that holds the point.

A long press (secondary button) always takes the point. The map only moves
if the card would hide the pin (`MapView.reveal()`).

# Routes

- "Route To Here" takes the chosen place as one end and opens the search
  for the other. Once both are there the route is asked for by itself;
  after later changes the user taps "Show Route", so that swapping and
  options do not each send a request.
- Leaving the page drops an answer still to come. Ends without a route are
  forgotten, a single end is kept: the other one may be picked on the map.
- A step's way is the part since the last instruction. The ring marks
  where the current step begins.
- The options page is built from `options_form`, which only comes with a
  route: it is kept, and the row is insensitive until the first route.
  Chosen options are sent whole. Options the server refuses are dropped.

# Links

Only `http` and `https` addresses with a host are kept when the answer is
parsed, and `Window.open_link()` checks again: any other scheme would start
whatever app takes it, and the user sees only the server's title.

# Kept per server

`$XDG_DATA_HOME/semita/<server>/state.json`: level and view, the last 8
places, chosen route options and the last `options_form`. Never points on
the map or moving places, which can be where a person is.

# Fresh data

At the start, on "Try Again", when the network comes back while offline,
and when the window becomes active after more than two minutes. Nothing
polls. `last_map_update` of `updates/fetch/` is compared each time; a new
value reloads the tiles.

# Where the next slices hook in

- **Own position:** `MapPage.corner` is an empty box over the lower left
  of the map for the button; `MapView.set_position()` draws. A
  `Locator` belongs to a client: make it in `Window.open()`. A position is
  a `Location`, so `Routes.set_end("origin", fix.location)` works.
- **Preferences:** the menu in `ui/map_page.py` and an action in
  `main.py`. `Window.open(Client(address))` changes the server; nothing of
  the old one stays. `development.server_address()` is where the kept
  address goes. `OptionsPage` does not need the plan page.
