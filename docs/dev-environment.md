---
type: Playbook
title: Development environment
description: Commands that set up a host or cloud container, run the app and the checks and take screenshots, and the network hosts needed.
tags: [development, testing, network, cloud]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
---

# Setup

Tried on 2026-12-28 in a cloud container with Ubuntu 24.04, as root, from
the directory above the repositories:

```sh
SETUP_PROFILE=ci bash phosh-toolkit/setup.sh
```

This installs PyGObject, GTK 4.14, libadwaita 1.5, Broadway and the
validators. It works for **`/usr/bin/python3.12` only**: `python3` is
another version there and `import gi` fails with it. For Flatpak builds
run the same line without `SETUP_PROFILE=ci`.

The first check installs the rest (libsoup and libsecret typelibs, pytest,
xvfb) and fetches the pinned toolkit into `.phosh-toolkit/`:

```sh
scripts/check.sh
```

# Check

`scripts/check.sh` is what CI's job `test` runs: Ruff, metadata, tests.
Arguments go to pytest:

```sh
scripts/check.sh tests/test_metadata.py -k pin
```

REUSE is checked by CI's Flatpak workflow; locally:

```sh
uvx reuse@6.3.0 lint
```

# Run and screenshot

From the repository, after one run of the check:

```sh
PYTHONPATH=.phosh-toolkit/lib /usr/bin/python3.12 -m semita
```

```sh
../phosh-toolkit/scripts/screenshot.sh -o shot.png -e PYTHONPATH=$PWD:$PWD/.phosh-toolkit/lib -- /usr/bin/python3.12 -m semita
```

```sh
../phosh-toolkit/scripts/screenshot.sh -W 1000 -H 700 -o wide.png -e PYTHONPATH=$PWD:$PWD/.phosh-toolkit/lib -- /usr/bin/python3.12 -m semita
```

This asks the live server. Switches (`semita/development.py`):

| Variable | Effect |
|---|---|
| `SEMITA_SYNTHETIC_TILES=1` | draws synthetic tiles instead of loading real ones; everything else is live. For hosts without access to the tile server |
| `SEMITA_DEMO=$PWD/tests` | plays an [invented venue](decisions/demo-venue.md) on localhost, no network. Used for the release screenshots. One route is known: Info Desk to Lecture Room 4. With `SEMITA_POSITION` too, this venue asks for no consent and stores none; a server chosen in the preferences asks as usual |
| `SEMITA_SERVER=https://39c3.c3nav.de` | another server than the one in the preferences |
| `SEMITA_SCHEDULE=https://…/schedule.json` | the [schedule](schedule.md) to show with any server; the invented venue has an invented one of today and tomorrow |
| `SEMITA_NOW=14:20` | plays this time of today in the schedule, for screenshots that look the same at any hour |
| `SEMITA_POSITION=walk` | an invented position that moves on every 4 s, described by the real server (one request each time: not for long); also `still`, `searching`, `not-at-venue` or a `Reason` such as `wifi-off`. No Wi-Fi is read; consent is asked for as usual |

The offline download goes to the tile server also with synthetic tiles. To
try it, serve the invented venue (`tests.demo_server.serve()`), name
its address in `SEMITA_SERVER`, download, and stop it for a start without
network.

Clicks and keys: `xvfb-run` with `mutter --x11`, `GDK_BACKEND=x11`,
`GSK_RENDERER=cairo`, then `xdotool` and `import -window root shot.png`.

Everything the map widget can draw at once, with synthetic tiles (level id
as an optional argument):

```sh
../phosh-toolkit/scripts/screenshot.sh -o shot.png -d 6 -e PYTHONPATH=$PWD:$PWD/.phosh-toolkit/lib -- /usr/bin/python3.12 -m tests.demo_map 215
```

`-a app.about -i de.nexumia.Semita` opens an action first. Screenshots in
the repository's root are ignored by Git. `SEMITA_DEBUG=1` shows the
app's debug log.

# Release screenshots

`release.toml` lists them, CI takes them from the built Flatpak. From the
source tree, one of them (actions: [commands](commands.md)):

```sh
../phosh-toolkit/scripts/screenshot.sh -o shot.png -i de.nexumia.Semita -a "app.show-place('cafe')" -e SEMITA_DEMO=$PWD/tests -e SEMITA_POSITION=still -e PYTHONPATH=$PWD:$PWD/.phosh-toolkit/lib -- /usr/bin/python3.12 -m semita
```

# Hosts

| Host | For | On 2026-12-28 |
|---|---|---|
| `40c3.c3nav.de` | API of the default server | answers |
| `39c3.c3nav.de` | API of last year's server | answers |
| `tiles.40c3.c3nav.de` | map tiles | **blocked** (proxy `403`) |
| `tiles.39c3.c3nav.de` | map tiles of last year | not tried |
| `api.events.ccc.de` | [schedule](schedule.md) of 40C3 | answers |
| `fahrplan.events.ccc.de`, `events.ccc.de` | looking for a schedule's address; web pages of events | answer |

In cloud sessions the API and schedule hosts are allowed in the environment "nexumia
Phosh apps" only; a session in the Default one gets a proxy `403` and has
to be moved there.

Plus the toolkit's needs (Ubuntu mirrors, PyPI, GitHub, Flathub for
builds). Until the tile host is allowed, the map can only be developed
with synthetic tiles and must be checked on a machine with access.

# Test data

- `tests/fixtures/40c3/`: answers of the live server from 2026-12-28.
  Lists are shortened (17 of 1044 locations, five ids per list), nothing
  is invented.
- `tests/demo_venue.py` is an invented building, `tests/demo_server.py`
  serves it, `tests/floor_plan.py` draws its tiles.
- `tests/synthetic_tiles.py` makes plain coloured PNGs. They are
  synthetic and show no real map. The black square is a tile's top left
  corner.
