* **Creation**: [offline maps](../offline-maps.md) and [how they are downloaded](../decisions/offline-download.md) (#6). The server's cache package is not for apps.
* **Update**: [structure of the UI](../ui-structure.md): own position with consent per server, following, routes from it; preferences with server, style, route options (#5, #6).
* **Update**: [position from Wi-Fi](../positioning.md): the connected access point is read on the station's scale only when the last scan ended at least 7 s ago (#14).
* **Update**: [map widget](../map-widget.md): `follow()`, `moved`, a coarser tile for one that fails. Toasts lift the buttons over the map (#17). [Development environment](../dev-environment.md): `SEMITA_POSITION`.
* **Update**: [own position](../ui-structure.md#own-position): a view that shows the position is never stored, also not after turning it off. [Offline maps](../offline-maps.md): a full disk stops the download.
