---
type: Concept
title: Locator
description: The package semita/position - public API, states, pace of the scans and modules of the user's position from Wi-Fi.
tags: [positioning, wifi, networkmanager, privacy, python]
resource: ../semita/position/
generated: { by: claude-code/2.1.358, at: 2026-12-28T06:00:00Z }
---

No GTK, no question to the user: the caller asks for consent
([decision](decisions/positioning.md)) and shows the texts. Not tried
with a real NetworkManager or access points, only with a stand-in on a
private bus. Facts: [position from Wi-Fi](positioning.md).

# Use

Main loop only; nothing blocks it. A new `Client` needs a new `Locator`.

```python
locator = Locator(client)  # does nothing yet
locator.connect("state-changed", on_state)  # read .state and .reason
locator.connect("fix-changed", on_fix)  # read .fix, a Fix or None
locator.start()  # the user agreed
locator.set_visible(False)  # map hidden: no scan, no question
locator.refresh()  # locate button: now, not in 30 s
locator.stop()  # turned off, or the window closes
```

`Fix`: `level` (id), `x`, `y`, `precision` (radius in metres or None),
`time` (of the scan, seconds of `CLOCK_BOOTTIME`) and `location`, the
`semita.api` `Location` that `client.route()` takes as an end.

| `state` | Meaning |
|---|---|
| `OFF` | before `start()`, after `stop()` |
| `SEARCHING` | no answer yet, or the server does not know the access points |
| `LOCATED` | `fix` is set |
| `NOT_AT_VENUE` | none of the event's networks, as the server names them, is heard; nothing was sent |
| `UNAVAILABLE` | `reason`: `NO_NETWORK_MANAGER`, `NO_WIFI`, `WIFI_OFF`, `DENIED`, `OFFLINE`, `SERVER`, `REFUSED` |

A fix stays for 75 seconds without a newer one, as in the web client;
until then the state stays `LOCATED` whatever fails. In every state but
`OFF` the locator goes on trying. While hidden it keeps the state; after
that it scans at once.

# Pace

From the start of one scan to the next: 8 seconds while the position
moves by more than 5 m, doubling to 30 while it does not and to 60
without a position; at least 20 after a server error; at least 4 however
often `refresh()` is called. Others: `Locator(client, pace=Pace(fastest,
settled, lost))`. There is no scan of its own when one ended less than 4
seconds ago.

# Modules

| Module | Job |
|---|---|
| `locator` | states, timers, dropping stale answers |
| `pace` | the time between scans |
| `networks` | which access points may be sent |
| `scanner` | one scan over NetworkManager |
| `steps` | asynchronous D-Bus calls as one sequence |
| `access_points` | both percent scales to dBm, age to metres |
