---
type: Reference
title: Position from Wi-Fi
description: Request and answer of POST positioning/locate/ and how a Linux phone gets the values from NetworkManager, with the conversion from percent to dBm.
tags: [positioning, wifi, networkmanager, privacy, dbus]
generated: { by: claude-code/2.1.358, at: 2026-12-28T02:30:00Z }
sources:
  - id: server
    resource: https://github.com/c3nav/c3nav/tree/2d51d31
    title: c3nav server source, commit 2d51d31 (the version 40c3.c3nav.de reports on /about/)
  - id: live
    resource: https://40c3.c3nav.de/api/v2/openapi.json
    title: Live API of 40c3.c3nav.de, requests on 2026-12-28
  - id: nm
    resource: https://github.com/NetworkManager/NetworkManager/blob/main/introspection/org.freedesktop.NetworkManager.AccessPoint.xml
    title: NetworkManager D-Bus interface AccessPoint
  - id: nm-quality
    resource: https://github.com/NetworkManager/NetworkManager/blob/main/src/core/nm-core-utils.c
    title: NetworkManager, nm_wifi_utils_level_to_quality()
  - id: nm-wifi
    resource: https://github.com/NetworkManager/NetworkManager/blob/main/src/core/devices/wifi/nm-device-wifi.c
    title: NetworkManager, _scan_kickoff(), read on 2026-12-28
  - id: nm-station
    resource: https://github.com/NetworkManager/NetworkManager/blob/main/src/libnm-platform/wifi/nm-wifi-utils-nl80211.c
    title: NetworkManager, nl80211_xbm_to_percent() and periodic_update() in nm-device-wifi.c, read on 2026-12-28
---

Everything was tried on 2026-12-28, a real position at 40C3 on a
Fairphone 6.

# Request

`POST /api/v2/positioning/locate/` with a **session key**
([API](c3nav-api.md#authentication)); `anonymous` gets `403 You need a
non-readonly API access key for this endpoint.`

```json
{"wifi_peers": [{"bssid": "02:00:00:00:00:01", "ssid": "40C3",
                 "rssi": -60, "frequency": 5180, "moved_since": 4.5}],
 "ibeacon_peers": []}
```

- Both lists are required, also when empty.
- `bssid`, `ssid` and `rssi` (dBm, a negative whole number) are required
  per peer. `frequency` is documented as kHz, but the example is 2472:
  send MHz.
- `moved_since`: metres walked at most since the measurement, about 1.5 ×
  its age in seconds.
- `distance`, `ranging_*`, `ap_name`: 802.11mc ranging and vendor data,
  which NetworkManager does not offer; leave them out.
- The server ignores networks whose name is not one of the event's
  (40C3: `40C3`, `40C3-open`, `40C3-legacy`) and access points between
  -10 and 0 or below -90 dBm for one of its methods. The API does not
  tell the names, only the web page (`data-ssids`, `Client.wifi_names()`).

# Answer

`location` (null or a place, fixture `locate_position`), `precision` in metres (radius, null
if unknown), `precision_y`, `precision_rot`, `precision_z`,
`suggested_peers` (for ranging only). No position is a normal `200` with
`location: null` (fixture `locate_no_position`).

The `location` is like a [custom location](c3nav-api.md#locations) with
`id` (`c:…`), `level`, `space`, `title` and `geometry` (a GeoJSON point),
but **without `locationtype`, `point` and `bounds`**, other than the
schema says; `precision` was null. `semita/api/position.py` takes the
point from `level` and `geometry`. The fixture has the keys of the real
answer and the invented values of `location_custom`.

The web client sends a scan about every 30 seconds, or as often as the
phone's app wants, never faster than every 4, waits 20 seconds after an error and keeps the last position for
75 seconds.

# Values from NetworkManager

System bus, `org.freedesktop.NetworkManager`; read by
`semita/position/scanner.py` ([locator](locator.md)).

1. Property `Devices`, keep those with `DeviceType` 2 (Wi-Fi).
   `State` below 30 or `WirelessEnabled` false: Wi-Fi is off.
2. `Device.Wireless.RequestScan({})`. Polkit may refuse it, older
   versions refuse it when a scan just ran: then use the list as it is.
   Current versions accept it always, but while connected start a scan at
   most every 8 seconds (1.5 otherwise) and put earlier requests off
   without an error.[^nm-wifi] Finished when `LastScan` (milliseconds of
   `CLOCK_BOOTTIME`) changes.
3. `GetAllAccessPoints`, per object:[^nm]

| Property | Use |
|---|---|
| `HwAddress` | `bssid` |
| `Ssid` (bytes) | `ssid`, UTF-8 |
| `Frequency` (MHz) | `frequency` |
| `Strength` (0…100 %) | `rssi`, converted |
| `LastSeen` (seconds of `CLOCK_BOOTTIME`, -1 never) | age, for `moved_since`; drop old ones |

`Strength` is no dBm value. NetworkManager computes `100 -
int(100 * (-40 - dBm) / 60)` with dBm limited to -100…-40;[^nm-quality]
the way back is

```
rssi = round(0.6 * strength - 100)
```

Everything stronger than -40 dBm becomes -40.

## The connected access point

While connected (device state 100), NetworkManager overwrites the
`Strength` of the active access point every 6 seconds, except during a
scan, with the station's signal on another scale:[^nm-station] `100 -
70 * (-20 - dBm) / 70` with dBm limited to -90…-20, so

```
rssi = strength - 120
```

A scan writes its own scale over it, and nothing says which of the two a
value is on. So the scanner reads it **before** it asks for a scan and
takes it for the station's only if the last scan (`LastScan`) ended at
least 7 seconds ago or never, when the periodic update has run. Otherwise,
and below 30, which only a scan gives, it is converted as a scan's. That
is not rare: while the user moves, a scan starts 3 to 6 s after the last
one.

The two mistakes are not equally bad. A scan's value read as the
station's is up to 20 dB too strong, and the server picks the room by the
strongest access point; a station's value read as a scan's is at most
12 dB too weak.

Assumption, to confirm on a real phone (only read in the source): the
value before a scan is the station's.

# Permission

`--system-talk-name=org.freedesktop.NetworkManager` in the manifest is
the only way to the access points: no portal gives them, and D-Bus
permissions cannot be narrowed to single methods. The name would also
let the app read and change connections; it calls only `GetAll`,
`RequestScan` and `GetAllAccessPoints`.

# Privacy

The scan says where somebody is. What leaves the phone, and only while
locating is on and the map is visible:

- to the chosen server: BSSID, name, signal strength, frequency and
  `moved_since` of the access points of the **event's networks**, with a
  session key that belongs to no account;
- if none of them is heard, nothing;
- if the names are not known, nothing. There is no substitute, also not
  the network the phone is connected to (it may be the one at home).

The names come from the web page once per run and are kept on disk. If
reading it fails, the last ones are used. Without any, the
[locator](locator.md) is `UNAVAILABLE` (`OFFLINE`, `REFUSED` or
`SERVER`) and reads again: offline with the next round, otherwise after
10 seconds, doubling to 120. A page that names no network is also
`UNAVAILABLE` (`SERVER`): the app cannot find positions on such a
server; it reads again after 10 minutes.

Other networks stay in memory until the scan is sorted out. Scans,
positions and the session key are never logged or stored; the classes
holding them show no values in their `repr`
([decision](decisions/positioning.md)).

[^server]: c3nav server source, commit 2d51d31
[^nm]: NetworkManager D-Bus interface AccessPoint
[^nm-quality]: NetworkManager, nm_wifi_utils_level_to_quality()
[^nm-wifi]: NetworkManager, _scan_kickoff()
[^nm-station]: NetworkManager, nl80211_xbm_to_percent() and periodic_update()
