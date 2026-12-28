# Venue Map (Semita)

*Venue Map* is the name you see in the app grid; the code name *Semita*
(Latin for footpath) is used for the repository, app id and package.

Finds rooms at an event and leads you there: an app for
[Phosh](https://phosh.mobi/) phones and the desktop, made with GTK4 and
libadwaita. It works with [c3nav](https://github.com/c3nav/c3nav)
servers, such as the one of the Chaos Communication Congress, and opens
the map of 40C3 by default.

- Floor plans of every level, moved and zoomed with your fingers
- Search for rooms, assemblies, food and toilets while you type
- Routes over all levels, step by step, without stairs if you like
- Your own position from the event's Wi-Fi, only if you turn it on
- The map and the search without network

Semita is an independent client. It is not affiliated with c3nav, the
Chaos Computer Club or any event.

## Install

Once version 0.1.0 is out: on the phone, open
<https://flatpak.nexumia.de/> and tap Venue Map; GNOME Software installs
it and keeps it updated. Or in a terminal:

```sh
flatpak remote-add --user --if-not-exists nexumia https://flatpak.nexumia.de/nexumia.flatpakrepo
```

```sh
flatpak install --user nexumia de.nexumia.Semita
```

Until then, and to try what is new on `main`: *Venue Map (Nightly)*. Get
`de.nexumia.Semita.Devel-aarch64.flatpak` (phone) or `-x86_64.flatpak`
from the [nightly release](https://github.com/nexumia-de/semita/releases/tag/nightly)
and install it with [Flathub](https://flathub.org/setup) set up:

```sh
flatpak install --user de.nexumia.Semita.Devel-aarch64.flatpak
```

## Privacy

The app talks to the map server you chose and to nobody else, unless you
report a problem (GitHub) or open a link. There is no account and no
tracking. The server sees your network address, like that of any web
page, and:

| What | When |
|---|---|
| which part of the map and which place you look at | while you use the map |
| a point on the map | when you tap or hold there |
| start, destination and options of a route | when you ask for one |
| what the phone hears of the event's own Wi-Fi access points | only after you agreed, while the map is on the screen |

What you type into the search stays on the device. Details, and what is
stored where: [docs/privacy.md](docs/privacy.md).

## Without network

What you have seen stays on the device; *Preferences → Offline Map*
downloads the rest, slowly, to spare the server. Map and search then work
without network. Routes and your position are computed by the server and
need a connection.

## Known limits

- **Never tried so far:** the app with real map pictures and on a real
  phone ([#16](https://github.com/nexumia-de/semita/issues/16)), and the
  position from real Wi-Fi at an event
  ([#18](https://github.com/nexumia-de/semita/issues/18)). It was built
  with drawn test pictures and an invented position; the map may look
  wrong or not appear.
- The position works only at an event whose server knows its access
  points, and only with NetworkManager.
- Rooms, routes and their texts are the event's. If something is wrong
  there, tell the event.
- The app is in English; names and instructions come in your language if
  the server has them.
- No accounts, map editor, quests or mesh of c3nav.

## Data and credits

Maps come from the chosen server at run time; the header bar names it.
c3nav, the software of those servers, is made by its contributors and
licensed under Apache-2.0; Semita contains none of it. The events state
no licence for their map data, so the app ships none, and its pictures
show an invented venue
([decision](docs/decisions/demo-venue.md)).

## Support

Semita is free for everyone. If you want to support its development and
more free apps, you can do so on
[Liberapay](https://liberapay.com/suitably).

## Development

This repository uses
[phosh-toolkit](https://github.com/nexumia-de/phosh-toolkit), checked out
next to it:

```
workspace/
  phosh-toolkit/
  semita/
```

Setup, running from the source tree and the check before every push:
[docs/dev-environment.md](docs/dev-environment.md).

## Licence

[AGPL-3.0-or-later](LICENSE); contributions under the terms of
[CONTRIBUTING.md](CONTRIBUTING.md).
