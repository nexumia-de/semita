---
type: Concept
title: Schedule of the event
description: Where the schedule comes from, its format, how its rooms are found on the map (checked with 40C3), the package semita/schedule, the timeline pages, where a timeline opens and the ways between timeline and map.
tags: [schedule, timeline, data, ui]
resource: ../semita/schedule/
generated: { by: claude-code/2.1.358, at: 2026-12-29T00:15:00Z }
verified: { by: claude-code/2.1.358, at: 2026-12-28T13:00:00Z }
sources:
  - id: schedule
    resource: https://api.events.ccc.de/congress/2026/schedule.json
    title: Schedule of 40C3, read on 2026-12-28
  - id: gtk
    resource: https://github.com/GNOME/gtk/tree/4.24.0
    title: GTK 4.24.0 and 4.14.5, gdkframeclock.c, gdksurface.c, gtkwindow.c, gtklistbox.c, gtkviewport.c and gtkadjustment.c
  - id: adw
    resource: https://github.com/GNOME/libadwaita/blob/1.10.0/src/adw-navigation-view.c
    title: libadwaita 1.10.0 and 1.5.0, adw-navigation-view.c
---

The owner asked for the event's calendar in the app (issue 32): a
timeline, from a place on the map straight to its timeline, and from an
event of the timeline straight to its place on the map.

# Source

A c3nav server does not say where the schedule of its event is: no
endpoint of the [API](c3nav-api.md) names it. `semita/schedule/sources.py`
therefore lists the events the app knows by the host of their map:

| Map | Schedule | On 2026-12-28 |
|---|---|---|
| `40c3.c3nav.de` | `https://api.events.ccc.de/congress/2026/schedule.json` | answers, 2.9 MB, with `ETag`, 1143 events in 69 rooms on 4 days[^schedule] |
| `39c3.c3nav.de` | not known | `…/congress/2025/schedule.json` answers `404` |

Also `404`: `fahrplan.events.ccc.de/congress/2026/fahrplan/schedule.json`
and `…/schedule/export/schedule.json`. A map without an entry has no
schedule button; nothing else changes for it.

# Format

The schedule.json of the c3voc tools, the same file other schedule apps
read. What the app uses of `schedule.conference`:

- `title`, `rooms[]`: `name`, `guid`, `assembly` (`name`, `guid`, `slug`).
- `days[]`: `index`, `day_start`, `day_end` with offset (06:00 to 06:00
  of the next day at 40C3) and `rooms`: `{room name: [event]}`.
- Event: `guid`, `date` (start with offset), `duration` (`HH:MM`), `room`,
  `title`, `subtitle`, `track`, `type`, `language`, `abstract` (else
  `description`), `persons[].public_name`, `url`.

`track` is null for 845 of the 1143 events and `type` is `other` for 488:
the timeline shows the track, else the type unless it is "other". Times
are shown in the offset the file gives them, not in the phone's time
zone: the user is at the event. An event the app cannot read (no title,
room or offset, an odd duration) is left out and the others stay; a day
without an offset makes the whole file unreadable. A duration may be
`D:HH:MM`. An address that is no `http(s)` one is dropped.

# Rooms on the map

`schedule.match(schedule, places)` gives `{room name: place}`. In this
order, for places with a point:

1. the room's `guid` is a word of the place's `add_search`,
2. the place's title is the room's name (case ignored),
3. the `guid` of the room's assembly is a word of `add_search`,
4. the place's slug is the assembly's.

Checked with the live data of 40C3: 364 events by 1, 375 by 2, 354 by 3,
none more by 4, **50 without a place** (9 rooms, mostly "Call for Art"
spaces named after a hall and a floor). 3 and 4 give the area of the
assembly for each of its rooms, e.g. three workshop tables of one
assembly are one place.

# Code

| Module | Job |
|---|---|
| `schedule/model.py` | `Schedule`, `Day`, `Room`, `Event`; `parse(data)` |
| `schedule/rooms.py` | `match()` |
| `schedule/current.py` | `current_day()`, `current_event()`: where a timeline opens |
| `schedule/sources.py` | `schedule_address(server)` |
| `api/client.py` | `Client.document(url, parse)`: JSON of another address, in the data cache with its `ETag` |
| `ui/agenda.py` | `Agenda`: loads, matches, tells the place card, opens the pages |
| `ui/schedule_page.py`, `event_row.py` | the timeline |
| `ui/event_list.py` | `EventList`: its rows, and where the list stands |
| `ui/event_page.py` | one event |
| `ui/star.py`, `swipe.py`, `sliding_row.py`, `scroller.py` | [favourites](favourites.md): the star button; when a drag on a row is a swipe; a row whose content moves aside; what GTK's scroller does with a finger that goes sideways |
| `ui/times.py` | texts for times |

The schedule is read with [`follow`](api-client.md): the copy on disk at
once, then the server with `If-None-Match`. That happens whenever the
venue is read ([fresh data](ui-structure.md#fresh-data)), so at most as
often as the map asks, and never by a timer. The file goes to no log and
holds nothing about the user.

# Pages and ways

- **Timeline** (`SchedulePage`): the events of one day in the order of
  their start, each with start and end, title, room and track. The days
  are buttons in the bottom bar (a drop-down above five days). It opens
  [at the current time](#where-the-timeline-opens). What runs is bold and
  says "Now", what is over is dimmed. A time grid with a column per room
  was not built: 69 rooms do not fit 360 px, and nothing scrolls sideways
  ([adaptive UI](../../phosh-toolkit/docs/adaptive-libadwaita.md)).
- **From the map to the timeline**: the search bar has a schedule button
  (whole event). The card of a chosen place with events says what runs
  there or comes next ("Now until 15:00", "Next at 14:30", "Next on Tue 29
  at 11:00"); a tap opens the timeline of that place. A space (a hall)
  also counts the rooms whose point lies in its box on its level, so a
  hall lists what its assemblies do.
- **From the timeline to the map**: the pin button of a row and "Show on
  Map" on the event's page go back to the map and choose the place, as a
  search does. From there "Route To Here" is one tap. Rooms that are not
  on the map have no pin.
- **Favourites**: the star of a row or of the event's page, or a swipe of
  the row to the left ([favourites](favourites.md)).
- The line on the card is worked out when a place is chosen and when the
  schedule arrives, not by a clock.

Tried on 2026-12-28 with the invented venue (`tests/demo_schedule.py`,
today and tomorrow) at 360×720 and 1000×700, and with the live schedule
of 40C3 on synthetic tiles: the 391 rows of its second day are made in 0.2 s
on the cloud host, 0.13 s of it without the star. Not verified: a phone.

# Where the timeline opens

At the current time, each time it is opened, also the one of a place
(asked for by the owner on 2026-12-28). `schedule/current.py` says what
that is:

- **Day**: the one that is on or comes next, unless all its events are
  over, else the last one with events.
- **Event** on a day that is on: the first still running of those that
  began last, else the next to come, else the last one. Not simply the
  first still running: a workshop from 10:00 to 22:00 held the second day
  of 40C3 at 10:00 all afternoon. What still runs from earlier is above
  and says "Now". Tried with the schedule of 40C3 for every five minutes
  of its days: the event at the upper edge had been running for at most
  1:55 h.
- On another day, also before and after the event: the top.
- Moments are compared, so the time zone of the phone does not matter.

The list goes there only when the page opens or another day is chosen.
Coming back from an event's page or to the open app does not move it.
When newer data arrives, the event at the upper edge stays where it is,
the keyboard focus stays with its event, and a list at the top stays at
the top.

`EventList` takes the position before the first picture is drawn: nobody
waits for it or sees the list move. It rests on this, read in the
sources[^gtk][^adw]. The timeline's tests pass with GTK 4.14.5 and
libadwaita 1.5.0 and, on X11 and on Wayland, with 4.24.1 and 1.10.0 from
Ubuntu 26.10:

- Rows have no size before the next layout. GTK lays out in the `layout`
  signal of the frame clock and, asked for another layout, repeats it
  before it draws (at most four rounds). So a handler after GTK's own can
  measure the rows and still set the scroll position for this picture.
- `AdwNavigationView` moves the focus into a page as soon as it is
  pushed, the list box gives it to its `focus-child`, else to its first
  row, and the viewport scrolls there within 0.2 s.
- When the focused row is removed, the window moves the focus on after
  the next picture, to the first row: a refilled list would go back to
  the top. The new row of the event therefore takes the focus at once.
- While another window is active, GTK takes `FOCUS_WITHIN` and the focus
  child away from the list. Only `Gtk.Root.get_focus()` still names the
  row, and without it newer data would leave the focus on the back button.
- `Gtk.Adjustment.set_value()` ends a scroll animation that is running.

# Licence

The schedule states no licence. The app shows it and stores a copy in its
cache like any reader; nothing of it is in the app. The extract in
`tests/fixtures/40c3/schedule.json` has titles, rooms and times of nine
events and neither abstracts nor people
(`LICENSES/LicenseRef-event-schedule.txt`).

[^schedule]: Schedule of 40C3, read on 2026-12-28
[^gtk]: GTK 4.24.0 and 4.14.5: gdkframeclock.c, gdksurface.c, gtkwindow.c, gtklistbox.c, gtkviewport.c, gtkadjustment.c
[^adw]: libadwaita 1.10.0 and 1.5.0, adw-navigation-view.c
