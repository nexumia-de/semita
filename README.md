# Venue Map (Semita)

*Venue Map* is the name you see in the app grid; the code name *Semita*
(Latin for footpath) is used for the repository, app id and package.

Adaptive GTK4/libadwaita app for [Phosh](https://phosh.mobi/) phones and
the desktop that shows floor plans, finds rooms and leads you there. It
works with [c3nav](https://github.com/c3nav/c3nav) servers, such as the
one of the Chaos Communication Congress.

Status: map, search, place details and routes work; own position and
preferences are next. See the
[open issues](https://github.com/nexumia-de/semita/issues); the goals are
in [docs/roadmap.md](docs/roadmap.md).

Semita is an independent project and not affiliated with c3nav, the Chaos
Computer Club or any event.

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
