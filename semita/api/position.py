"""A position query (docs/positioning.md). Nothing here shows its values
in a repr, so that no log line or traceback tells where somebody is."""

from dataclasses import dataclass, field

from semita.api.models import Location


@dataclass(frozen=True, slots=True)
class WifiPeer:
    """An access point the phone hears."""

    bssid: str = field(repr=False)
    ssid: str = field(repr=False)
    rssi: int = field(repr=False)  # dBm
    frequency: int | None = field(default=None, repr=False)  # MHz
    moved_since: float | None = field(default=None, repr=False)  # metres

    def to_json(self):
        data = {"bssid": self.bssid, "ssid": self.ssid, "rssi": self.rssi}
        if self.frequency is not None:
            data["frequency"] = self.frequency
        if self.moved_since is not None:
            data["moved_since"] = self.moved_since
        return data


@dataclass(frozen=True, slots=True)
class Position:
    location: Location = field(repr=False)
    precision: float | None = field(repr=False)  # radius in metres

    @classmethod
    def parse(cls, data):
        """None when the server does not know the access points."""
        if data["location"] is None:
            return None
        return cls(Location.parse(_as_place(data["location"])), data.get("precision"))


def _as_place(found):
    """The location of a position as map/locations/c:…/ gives it: here the
    server leaves out the type, `point` and `bounds`."""
    place = {"locationtype": "customlocation", **found}
    if place.get("point") is None:
        x, y = found["geometry"]["coordinates"]
        place["point"] = [found["level"], x, y]
    return place
