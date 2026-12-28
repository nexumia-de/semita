---
type: Concept
title: Offline maps
description: The package semita/offline - which tiles are planned, how a download runs, goes on and ends, what is stored where and how deleting can be undone.
tags: [offline, tiles, cache, download]
resource: ../semita/offline/
generated: { by: claude-code/2.1.358, at: 2026-12-28T08:00:00Z }
---

Why it is slow and small: [decision](decisions/offline-download.md). What
works without network: [decision](decisions/offline-scope.md).

| Module | Job |
|---|---|
| `offline/plan.py` | `Plan.for_venue(venue)`: the tiles, from coarse to fine; `size()` estimates |
| `offline/download.py` | `Download`: runs a plan; signal `changed`, `phase`, `record`, `error` |
| `offline/storage.py` | `Storage`: `Record` on disk, size, deleting with a way back |
| `ui/offline.py` | `OfflineMap`: the window's download; tells the end when the preferences are closed |
| `ui/offline_group.py` | the rows in the preferences |

# A download

`start()` asks for `updates/fetch/` and refreshes settings, bounds, levels
and both lists of places, then loads tile after tile into the client's
normal cache. It goes on while the preferences are closed and the window is
hidden, as long as the phone is awake. Closing the window or changing the
server stops it; the `Record` (`offline.json` next to the cache) knows how
far it was, and "Continue" passes over what is there.

Each tile is looked up after loading: with a full disk the download stops
and says so. Problems are told in a toast, the row says how far it is.

The size is a guess: 20 kB per tile, from a preview image of the server,
until 20 tiles are stored; then their mean. **Not checked with real tiles**
([tiles](tiles.md)).

Tiles of the download are in the same cache as those seen: more than
300 MB of other tiles would push them out, about 20 downloads.

# Without network

The app starts from the copies ([client](api-client.md)). When a tile finer
than the stored ones fails, the map asks for the next coarser one
(`TileLayer._coarser`). A route says that it needs a connection.

# Deleting

"Delete Offline Data" empties both caches of the server at once by renaming
their folders to `….deleted`; Undo moves the files back. They are removed
for good when the toast or the dialog closes, or, if the app ended before,
the next time the preferences open. Last view, recent places and route
options are not part of it.
