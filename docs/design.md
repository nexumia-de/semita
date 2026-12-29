---
type: Concept
title: Visual design
description: Stock libadwaita with a raspberry accent, why that colour, the layout of the map page and the app's own icons.
tags: [design, accent, layout]
generated: { by: claude-code/2.1.358, at: 2026-12-28T23:30:00Z }
---

Semita follows the toolkit's
[visual design](../../phosh-toolkit/docs/design.md) and
[adaptive UI](../../phosh-toolkit/docs/adaptive-libadwaita.md) rules.

# Accent

Raspberry `#a8245f` with white text (contrast 6.8:1), set only in
`semita/style.css`. The same file repeats it as `@define-color` for
libadwaita 1.5 hosts (Ubuntu 24.04), which do not read the variables.

Route line, pins and the own position are drawn in the accent on the map.
40C3's area colours are light red, violet, green, orange and blue (legend
of theme 2); a dark raspberry is much darker than all of them. The signal
red `#E7514D` of first aid is the closest hue, so a route also has a
white border and pins have a shape. c3nav's own violet `#9673ff` is
avoided: the app must not look like the official one.

The [map widget](map-widget.md) draws these itself. It reads its colours
from `.semita-map-…` classes in `semita/style.css`, so they follow the
style; names on the map have a halo in the window's background colour and
can be read on light and dark tiles in both styles.

# Layout

- One `AdwNavigationView` per window; the map is its first page. Search,
  place details, route, options and steps are pushed onto it
  ([structure](ui-structure.md)).
- Below the map one bar: search, or the chosen place with both route
  buttons, or the route with the current step between Previous and Next.
  The step keeps room for two lines, so the buttons do not move.
- Over the map: level buttons at the lower right, the locate button
  ([states](ui-structure.md#own-position)) at the lower left.
- A [filter by category](ui-structure.md#categories) shows a chip at the
  upper left of the map and a dot on the level buttons that have such
  places. The dot is repeated in the button's tooltip and accessible name.
- The [schedule](schedule.md#pages-and-ways) is a list per day with the
  days as buttons in the bottom bar; the way to the map is a pin button
  of 44 px in each row. "Now" is a word and bold type, not a colour.
  Beside the pin is the star of the [favourites](favourites.md), filled or
  an outline; the accent colour is only behind the star of a swipe that
  counts.
- The search field is at the bottom, right above the on-screen keyboard.
- While a toast is shown on the map, the buttons over the map move up.
- "Delete Offline Data" is no red button: it can be undone.
- Offline: a banner; no map at all: a status page. "No route" is a banner
  on the route page, in the server's words.
- The header bar names the server below the title: it is the source of
  the map ([licence](c3nav-api.md#licence-and-attribution)).
- Data colours: tiles and the legend come from the server and keep their
  colours in the dark style, unless the event has a dark theme.

# Icons

Adwaita has no toilets, elevator, stairs, first aid, route, swap, funnel
(`semita-categories-symbolic`),
"straight on" and the states of the locate button; `semita-…-symbolic` in
`data/icons` are drawn for this app.
The server's names are mapped in `semita/ui/icons.py`.

# Style

The preferences offer Follow System, Light and Dark
(`phosh_toolkit.style.style_row`); the choice is kept and applied at once.
