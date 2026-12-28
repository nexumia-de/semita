---
type: Reference
title: Bundled dependencies
description: Every module the Flatpak bundles, with pinned version, licence and how updates are found, and what runs only in development.
tags: [dependencies, licensing, flatpak]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
---

The rules are the toolkit's
[licensing](../../phosh-toolkit/docs/licensing.md) and
[dependency updates](../../phosh-toolkit/docs/dependency-updates.md). CI
fails if a module of `de.nexumia.Semita.yml` is missing here or installs
no licence files.

| Module | Version | Licence | Bundled inside | Update check |
|---|---|---|---|---|
| `phosh-toolkit` | v0.27.0 (20aa356) | GPL-3.0-or-later | – (`lib/phosh_toolkit/*.py`; Semita uses `feedback` with `keyring`, `headline`, `http`, `redirects`, `release_notes`, `route`, `settings`, `style`, `tasks`, `closing`, `widgets` and `whats_new`) | git tags |

GTK, libadwaita, libsoup, libsecret and Python come from the GNOME
runtime 51 and are not bundled. No map library
([decision](decisions/own-tile-widget.md)).

The toolkit is pinned in four places that change together: the manifest,
the three workflows that call it, `.pre-commit-config.yaml` and this
table (`tests/test_metadata.py` compares the first three).

# Development only

| Tool | Version | Licence |
|---|---|---|
| Ruff (`requirements-dev.txt`) | 0.17.8 | MIT |
| pytest, PyGObject | Ubuntu's | MIT, LGPL-2.1-or-later |
