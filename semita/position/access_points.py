"""NetworkManager's access points as the server wants them
(docs/positioning.md, "Values from NetworkManager"). No name, address or
strength is shown in a repr, so none gets into a log or traceback."""

import re
import time
from dataclasses import dataclass, field

from semita.api.position import WifiPeer

# Seconds after which an access point says little about where the phone is.
MAX_AGE = 30
# Metres per second somebody walks at most, as the server's API suggests.
WALKING = 1.5
_BSSID = re.compile(r"[0-9a-f]{2}(:[0-9a-f]{2}){5}")


def boottime():
    """Seconds that go on while the phone sleeps: NetworkManager's clock."""
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def dbm(strength):
    """A scan's percent as dBm, -100 to -40."""
    return round(0.6 * min(max(strength, 0), 100) - 100)


def connected_dbm(strength):
    """The percent of the access point the phone is connected to as dBm.
    NetworkManager overwrites it with the station's signal on another
    scale, 30 to 100 for -90 to -20 dBm; below 30 it can only be a scan's."""
    if strength < 30:
        return dbm(strength)
    return min(strength, 100) - 120


@dataclass(frozen=True, slots=True)
class Scan:
    """What the phone hears, as WifiPeers."""

    peers: tuple = field(repr=False)

    def of(self, names):
        """The peers of the networks with these `names`."""
        return [peer for peer in self.peers if peer.ssid in names]


def network_name(properties):
    """The name of an access point, or None if it is hidden or no text."""
    try:
        return bytes(properties.get("Ssid", ())).decode() or None
    except UnicodeDecodeError:
        return None


def peer(properties, now, connected=False):
    """The WifiPeer for the properties of an access point, or None if it
    is hidden, incomplete or was not heard for MAX_AGE. `now` is
    boottime(), `connected` whether "Strength" is on the station's scale."""
    name = network_name(properties)
    bssid = str(properties.get("HwAddress", "")).lower()
    strength = properties.get("Strength")
    seen = properties.get("LastSeen", -1)
    if name is None or not _BSSID.fullmatch(bssid) or strength is None or seen < 0:
        return None
    age = max(now - seen, 0)
    if age > MAX_AGE:
        return None
    frequency = properties.get("Frequency") or None
    rssi = connected_dbm(strength) if connected else dbm(strength)
    return WifiPeer(bssid, name, rssi, frequency, round(age * WALKING, 1))
