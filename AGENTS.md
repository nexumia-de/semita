@../phosh-toolkit/agents/core.md
@../phosh-toolkit/agents/gtk-app.md

# Semita

Indoor navigation client for c3nav servers; made for 40C3 on a Phosh
phone.

- App id: `de.nexumia.Semita`. Visible name: **Venue Map**, never with
  "c3nav" in it ([decision](docs/decisions/app-name.md)).
- Server facts: [docs/c3nav-api.md](docs/c3nav-api.md), tiles
  [docs/tiles.md](docs/tiles.md), routes [docs/routing.md](docs/routing.md),
  position [docs/positioning.md](docs/positioning.md). Check a fact marked
  "not verified" against the live server before building on it, and
  record the result there.
- The server runs the event: send `USER_AGENT`, use `ETag`, no request
  loops, no load tests, never `PUT`/`POST` anything but a route or a
  position query.
- Never log, store or put into fixtures: API keys, session cookies, Wi-Fi
  scans, positions of people (dynamic locations).
- Tests never touch the network. `tests/fixtures/40c3/` is recorded data;
  tiles made by `tests/synthetic_tiles.py` are synthetic, not real map
  content.
- Setup and hosts: [docs/dev-environment.md](docs/dev-environment.md).
