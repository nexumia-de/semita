---
okf_version: "0.2"
---

# Semita knowledge bundle

[Open Knowledge Format](https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md)
(OKF v0.2) bundle of this app. Shared Phosh knowledge lives in
[../../phosh-toolkit/docs/index.md](../../phosh-toolkit/docs/index.md).
Change history: one file per entry in [log.d/](log.d/).

# Plan

* [Roadmap](roadmap.md) - Goals; the work items are GitHub issues.

# Server

* [c3nav API](c3nav-api.md) - Endpoints, keys, coordinates, levels, locations, cache, errors, themes, licence of the map data.
* [Map tiles](tiles.md) - URL, zoom, arithmetic, access cookie; not verified with real tiles yet.
* [Routes](routing.md) - Request, options, answer, how to draw a route over levels.
* [Position from Wi-Fi](positioning.md) - Request, answer, values from NetworkManager, privacy.

# App

* [Structure of the UI](ui-structure.md) - Classes between client and map, the bar and the pages, what a tap means, the own position, the preferences, what is remembered.
* [Schedule of the event](schedule.md) - Source and format of the schedule, its rooms on the map, the timeline and the ways between timeline and map.
* [Favourites in the schedule](favourites.md) - The star and the swipe to the left, when a drag counts, where the marks are kept, GTK and sideways touches.
* [Map widget](map-widget.md) - Public API of `semita/map/`, its files, gestures, caches and what was tested how.
* [API client](api-client.md) - The package `semita/api`: calls, threading rule, cache, errors, keys, search index.
* [Offline maps](offline-maps.md) - The package `semita/offline`: which tiles, how a download runs and goes on, deleting with Undo.
* [Locator](locator.md) - The package `semita/position`: scan, states, pace; how the window uses it.
* [Visual design](design.md) - Raspberry accent, layout of the map page, own icons.
* [Privacy](privacy.md) - What the server learns and when, what is stored where, why each Flatpak permission is needed.
* [Actions from outside](commands.md) - The `app.*` actions for `gapplication`, keyboard shortcuts and the release screenshots.
* [Development environment](dev-environment.md) - Setup, check, screenshots, hosts, test data.
* [Dependencies](dependencies.md) - Bundled modules with version and licence.

# Decision records

* [Decisions](decisions/index.md) - Why the app is set up the way it is.
