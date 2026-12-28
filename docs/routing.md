---
type: Reference
title: Routes
description: Request and answer of POST routing/route/, how a route is split into levels, route options, and the cases without a route.
tags: [routing, api, map]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
sources:
  - id: server
    resource: https://github.com/c3nav/c3nav/tree/2d51d31
    title: c3nav server source, commit 2d51d31 (the version 40c3.c3nav.de reports on /about/)
  - id: live
    resource: https://40c3.c3nav.de/api/v2/openapi.json
    title: Live API of 40c3.c3nav.de, requests on 2026-12-28
---

# Request

`POST /api/v2/routing/route/`, key `anonymous` is enough:

```json
{"origin": 3, "destination": 274,
 "options_override": {"mode": "shortest", "walk_speed": "fast",
                      "restrictions": "normal", "way_types": {"1": "avoid_up"}}}
```

- `origin` and `destination` are a location **id as a number** or a point
  `"c:<level index>:<x>:<y>"`. Slugs such as `"p:951"` are refused
  (`422`).
- `options_override` is optional and applies to this request only. The
  schema requires `restrictions` inside it, although null is allowed.
  An anonymous key cannot save options on the server, so the app keeps
  them and sends them each time.

# Options

`GET routing/options/` gives the defaults. `mode`: `fastest`, `shortest`.
`walk_speed`: `slow`, `default`, `fast`. `restrictions`: `normal`,
`prefer`, `avoid`. `way_types`: way type id → `allow`, `avoid`, and for
those with separate directions also `avoid_up`, `avoid_down`.

`options_form` of a route answer describes all of them for a settings
page: `name` (`waytype_3` here means `way_types["3"]`), translated
`label`, `choices` (`name`, `title`), `value`. Build the page from it:
way types differ per event.

# Answer

Fixtures `route_3_274` (one level) and `route_3_476` (escalator, stairs
and elevator, 52 items). Always `200`; without a route there is `error`
(text to show, e.g. "Unreachable location.", fixture
`route_unreachable`) instead of `result`. Unknown ids give `422
{"detail": "origin"}`.

`result` has `origin` and `destination` (locations), `distance` (m),
`duration` (s), ready texts `distance_str`, `duration_str`, `summary`
("7 min 2 s (380 m)"), `options_summary`, and `items`. Each item is a
point the route goes to:

| Field | Meaning |
|---|---|
| `coordinates` | `[x, y, altitude]` |
| `level` | `{id, on_top_of}` when the route enters a new level here, otherwise null; the first item always has it |
| `space` | `{id}` when a new space is entered |
| `waytype` | `{id}` of the way that leads **to** this item, null for walking |
| `descriptions` | list of `[icon, text]`, the instructions; often empty |

Icons are Material Symbols names (`more_vert`, `done`) or file names of
the web client (`stairs-up.svg`, `escalator-down.svg`,
`elevator-up.svg`); the app maps them to its own symbolic icons.

# Drawing

- Items of an intermediate level (`on_top_of` set) belong to both main
  levels around them: draw that part on both, as a link to the other
  level.
- From main level directly to main level (elevator) the link is the last
  segment.
- For a point or a POI draw a line from the location's own `point` to the
  first item, and from the last item to the destination's.
- The path is a list of straight segments; the walked distance is the sum
  of their lengths.

`_display_route_result` in `c3nav.js` is the reference.[^server]

Two calls took 0.6 s and 2.1 s; show progress. Routes need the network:
the data for computing them on the phone is not public.

[^server]: c3nav server source, commit 2d51d31
