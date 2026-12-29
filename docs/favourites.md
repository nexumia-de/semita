---
type: Concept
title: Favourites in the schedule
description: How an event is marked (a star, a swipe to the left), when a drag on a row counts as that swipe, where the marks are kept, why there is no filter, and what GTK does with a finger that goes sideways.
tags: [schedule, timeline, gesture, state, ui]
resource: ../semita/ui/swipe.py
generated: { by: claude-code/2.1.358, at: 2026-12-29T00:15:00Z }
verified: { by: claude-code/2.1.358, at: 2026-12-29T00:15:00Z }
sources:
  - id: gtk
    resource: https://github.com/GNOME/gtk/tree/4.24.1
    title: GTK 4.24.1 and 4.14.5, gtkgesture.c, gtkgestureswipe.c, gtkgesturepan.c, gtkscrolledwindow.c and gtkwidget.c
  - id: adw
    resource: https://github.com/GNOME/libadwaita/blob/1.10.0/src/adw-swipe-tracker.c
    title: libadwaita 1.10.0 and 1.5.0, adw-swipe-tracker.c
---

The owner asked for it on 2026-12-28: events of the
[timeline](schedule.md#pages-and-ways) can be marked, with a star in each
row and by swiping the row to the left.

# Two ways

- **Star**: a button of 44 px at the end of each row and, with the word
  "Favorite", in the bottom bar of the event's page. This is the way
  everybody finds. It is filled or an outline, so the state does not hang
  on a colour; tooltip and accessible label say what a tap does ("Add to
  Favorites", "Remove from Favorites").
- **Swipe to the left**: the quick way. The row follows the finger or the
  pointer by up to 72 px and a star comes in behind it. From 64 px on it
  is the star the event will get, on the accent colour: letting go now
  counts, before it does nothing. Then the row goes back in 0.2 s. In
  right-to-left languages it goes to the right, because the swipe back
  goes to the left there.

No toast and no question: the star shows what happened, and the same
again undoes it.

The title of a row has up to three lines since then. The star leaves
162 px of 360 for it; with two lines 43 % of the titles of 40C3 would be
cut (27 % before the star), with three it is 20 %.

# When a drag is a swipe

`ui/swipe.py` decides once per drag, in functions that need no display:

| | |
|---|---|
| Direction known | after 16 px, as for libadwaita's swipe back[^adw] |
| A swipe | more than twice as far to the left as up or down, else the row stays |
| Letting go counts | 64 px after that, so 80 px from where the finger went down |

The row starts to move at the 16 px, so it does not jump. Once the drag is
a swipe, the row, its buttons and the list no longer take the touch for a
tap. A finger that is scrolling never gets here:
[GTK takes it first](#gtk-and-a-finger-that-goes-sideways).

`SlidingRow` only draws the content and the icon elsewhere. The list is
laid out once when the icon comes and when it changes, not for each
movement, and neither its size nor its position changes.

# What is kept

`favourites` in the server's
[`state.json`](ui-structure.md#kept-per-server): the ids of the events
(their `guid`) and nothing else. The id of an event that has gone from the
schedule stays, as it may come back with the next version. A file from
before has no such key; damaged content counts as none. Nothing of it is
sent or logged.

Only `Agenda.toggle_favourite()` changes it. It tells every open timeline
and event page, which change the star and keep the row. So the position of
the list and the keyboard focus stay as well, and a tap on a star that is
half hidden does not scroll to it.

# Not built: only favourites

A filter that shows only the marked events was considered and left out:
marking was asked for, and the stars are seen while scrolling. A filter
would need a place in the bottom bar, a state for "nothing marked" and
rules for [where the list stands](schedule.md#where-the-timeline-opens).

# GTK and a finger that goes sideways

The gestures of `GtkScrolledWindow` see a touch before those of the list.
Two of them do not suit rows that move sideways, in 4.14.5 as in
4.24.1[^gtk], and `ui/scroller.py` corrects them:

- `GtkGesturePan` decides whether a touch scrolls, by its first movement
  and for good: more than twice as far to the side as up or down, and it
  does not. A pixel of jitter was enough to let a swipe scroll, or to let
  nothing happen when a finger went up or down after it. Now the gesture
  waits for 6 px. The scroller takes a touch after 8.
- `GtkGestureSwipe` lets the list glide on. It keeps the movements of a
  touch that did not scroll and measures the speed of the next one from
  there: after a swipe, a tap made the list glide away. Now each touch has
  a record of its own, and the speed is worked out from it as GTK does.

GTK 4.24.1, with real touches after a swipe to the left:

| | GTK alone | corrected |
|---|---|---|
| A tap moves the list by | −126 to 8 px | 0 px |
| A flick of 90 px down starts to glide with | −223 to 311 px/s | 3000 to 3750 px/s |

Without a swipe before, a flick is as fast as with GTK alone.

libadwaita's swipe back goes by the first movement, too[^adw], and does not
start after a pixel in another direction. That is so without this feature
and on every page, so it was left alone.

GTK 4.14.5 also loses the touch after one that a button or a gesture has
taken: the gestures around it never see it end. 4.24.1 does not, and the
Flatpak has GTK 4.24, so nothing was done about it.

# Tried

On 2026-12-28 and 29 with the invented venue: GTK 4.24.1 with libadwaita
1.10.0 and 4.14.5 with 1.5.0, the app in a browser
(`GDK_BACKEND=broadway`) and a script in the page that makes touches and a
mouse, so that GTK gets real input: swipes of all lengths, slanted ones,
some that begin with a pixel in another direction, on the star or on the
pin, taps, scrolling, the swipe back, and each of these after another. The
tests pass with both versions on X11 and with the newer one on Wayland.
Broadway of 4.24.1 crashes now and then while it scrolls, also without
this feature. Not verified: a phone.

[^gtk]: GTK 4.24.1 and 4.14.5: gtkgesture.c, gtkgestureswipe.c, gtkgesturepan.c, gtkscrolledwindow.c, gtkwidget.c
[^adw]: libadwaita 1.10.0 and 1.5.0, adw-swipe-tracker.c
