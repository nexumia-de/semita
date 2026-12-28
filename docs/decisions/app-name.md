---
type: Decision Record
title: App name Semita, visible name Venue Map
description: Code name, app id and visible name, with the alternatives that were considered.
tags: [decision, naming]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
---

# Status

Accepted (2026-12-28), chosen by the agent under the toolkit's
[naming decision](../../../phosh-toolkit/docs/decisions/app-names.md).
The owner can change the visible name at any time; the app id stays after
the first release.

# Decision

- Code name **Semita** (Latin for footpath): repository, package
  `semita`, app id `de.nexumia.Semita`.
- Visible name **Venue Map**: it says what the app shows and works for
  any event.
- "c3nav" does not appear in the name, so that nobody takes the app for
  the project's own; the description says that it works with c3nav
  servers.

# Alternatives

| Code name | Visible name | Why not |
|---|---|---|
| Filum (thread, Ariadne's) | Indoor Map | fits any building, but the app only works where an event runs a server |
| Trames (side path) | Event Navigator | long under an icon in Phosh's app grid |
