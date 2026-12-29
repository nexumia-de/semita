---
type: Concept
title: Structure of the user interface
description: Which class does what between the API client and the map, how the bar below the map and the pushed pages work, what a tap means, the own position, the preferences and what is remembered.
tags: [ui, architecture, search, route, state]
generated: { by: claude-code/2.1.358, at: 2026-12-29T00:15:00Z }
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
| `ui/filters.py`, `ui/categories_page.py`, `ui/filter_chip.py` | `Filters`: the chosen categories and their spots; the page to choose them; what the map says about it |
| `ui/search_page.py`, `details_page.py`, `plan_page.py`, `options_page.py`, `steps_page.py` | pushed pages |
| `ui/agenda.py`, `schedule_page.py`, `event_list.py`, `event_row.py`, `event_page.py`, `times.py` | `Agenda`: the event's [schedule](schedule.md), its timeline and what the place card says of it |
| `ui/star.py`, `swipe.py`, `sliding_row.py`, `scroller.py` | marking an event as a [favourite](favourites.md) |
| `ui/positioning.py`, `ui/locate_button.py` | `Positioning`: consent, dot, following; the button |
| `ui/route_choices.py` | the route options, for the route page and the preferences |
| `ui/preferences.py`, `ui/server_page.py`, `ui/offline_group.py` | the preferences |
| `settings.py`, `venue/server_check.py` | style and server of the app; whether a map answers at an address |
| `ui/widgets.py`, `icons.py`, `texts.py` | shared parts; server icon names to symbolic icons; error texts |

Buttons use the window's actions (`win.route-to-here`, `win.next-step` …,
listed in `Window._add_actions`), so cards and pages know neither the
window nor each other.

# One bar, no bottom sheet

The bar below the map shows the chosen place, else the route, else the
search button (`Window.update_bar`). Everything longer is a pushed page.
The card of a place with events has a line that opens its timeline
([schedule](schedule.md#pages-and-ways)).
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

# Categories

A category is a `locationgroup` with members, in the server's order of
importance (`Venue.categories`). There are two uses, on purpose:

- **Filter** (`Filters`, the funnel button in the search bar): any number
  of categories; every place of them is a spot on the map, a disc with the
  category's icon, until the filter is cleared. A tap on a spot chooses
  that place, also at a zoom that shows no name there, and the filter
  stays. The chip over the map names the category or their number, opens
  the page and clears. Level buttons with spots get a dot. "Show on Map"
  fits the spots of the shown level, or of the level with most of them.
- **A category as a place** (search page): pins for its members and the
  card, whose "Route To Here" lets the server pick the nearest one.

A place in two chosen categories is one spot, with the icon of the one
chosen first. Moving places have no point in the list and get no spot.
The filter is not kept between two starts and ends with the server. A
row of chips to scroll sideways, as phone map apps have it, was not
built: at 360 px nothing scrolls horizontally
([adaptive UI](../../phosh-toolkit/docs/adaptive-libadwaita.md)), and a
server can have dozens of groups (40C3: 28). Spots of a large
category lie on top of each other until the map is zoomed in.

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
places, chosen route options, the last `options_form`, whether the
position may be asked for and the ids of the
[favourites](favourites.md#what-is-kept) in the schedule. Never points on
the map or moving places, which can be where a person is.

# Fresh data

At the start, on "Try Again", when the network comes back while offline,
and when the window becomes active after more than two minutes. Nothing
polls. `last_map_update` of `updates/fetch/` is compared each time; a new
value reloads the tiles. The [schedule](schedule.md) is asked for after
each of these reads, with its `ETag`.

# Own position

`Positioning` makes a [`Locator`](locator.md) with each client and starts
it only if the user agreed for this server: in the dialog of the first
tap or with the switch in the preferences. Then it runs at each start of
the app, while the map page is the visible one and the window not
suspended.

- The button's icon and name tell the state: off (crossed out), searching
  (empty ring), found (ring with a dot), following (filled), no position
  (exclamation mark). Why there is none is said in one toast after a tap,
  never by itself.
- A tap goes to the position and **follows** it: each new fix moves the
  map and its level until the map view emits `moved` (dragged, another
  level, another place).
- A view that shows where the user is, is not remembered, the one before
  stays (`ui/view_privacy.py`): less than a screen from where the map
  followed them or 50 m from their position. Another level or turning the
  position off changes nothing about that.
- "Route To Here" starts at the position if there is one and no start was
  chosen; the search for the start offers "My Position" first. When the
  route is asked for again, the position of that moment is sent.

# Preferences

One page, ordered by use: position, offline map ([how](offline-maps.md)),
server and route options, style. The server page checks an address first;
`Window.open(Client(address))` then changes the server, and nothing of the
old one stays. The route options are those of the route page, so they too
exist only after the first route: the server sends their form with it.

Style and server address are in `$XDG_CONFIG_HOME/semita/settings.json`.
