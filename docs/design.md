---
type: Concept
title: Visual design
description: Stock libadwaita with a raspberry accent, why that colour, and the planned layout of the map page.
tags: [design, accent, layout]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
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
  place details and route steps are pushed onto it.
- Most used controls at the bottom: search, locate, level buttons.
- Data colours: tiles and the legend come from the server and keep their
  colours in the dark style, unless the event has a dark theme.

# Style

Light and dark follow the system. The preferences will offer Follow
System, Light and Dark (`phosh_toolkit.style.style_row`).
