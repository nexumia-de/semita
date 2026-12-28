# Decision records

* [App name](app-name.md) - Semita / Venue Map; alternatives Filum / Indoor Map and Trames / Event Navigator.
* [Native GTK app](native-gtk.md) - No web view: offline data, Wi-Fi position and phone use need an own client.
* [Own tile widget](own-tile-widget.md) - libshumate only knows Mercator; c3nav uses flat metres with negative zoom.
* [Server address](instance-url.md) - A preference, 40c3.c3nav.de by default; nothing about an event is built in.
* [Offline scope](offline-scope.md) - Places and tiles are cached, routes and position are online only.
* [Offline download](offline-download.md) - One tile after the other, only where places are, at most 1500.
* [Demo venue](demo-venue.md) - Screenshots and demo show an invented building, no recorded map.
* [Positioning](positioning.md) - Opt-in Wi-Fi scan through NetworkManager's D-Bus interface.
* [AGPL-3.0 license](license.md) - Like the sibling apps.
