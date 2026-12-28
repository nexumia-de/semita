"""One Wi-Fi scan through NetworkManager on the system bus."""

import logging
from enum import StrEnum

from gi.repository import Gio, GLib

from semita.position.access_points import Scan, boottime, peer
from semita.position.steps import PROPERTIES, PropertyChange, Run, call, system_bus, together

log = logging.getLogger(__name__)

NM = "org.freedesktop.NetworkManager"
NM_PATH = "/org/freedesktop/NetworkManager"
DEVICE = f"{NM}.Device"
WIRELESS = f"{NM}.Device.Wireless"
ACCESS_POINT = f"{NM}.AccessPoint"

_WIFI = 2  # NMDeviceType
_DISCONNECTED = 30  # NMDeviceState; below it the device cannot scan
_ACTIVATED = 100  # connected
# Seconds a finished scan, whoever wanted it, is used without a new one.
FRESH = 4
# Seconds after the end of a scan until the strength of the connected access
# point is surely the station's again: NetworkManager reads it every 6.
STATION = 7
# NetworkManager takes a request while connected at most every 8 seconds
# and puts an earlier one off without an error; a scan takes 2 to 5.
SCAN_TIMEOUT = 12
_DENIED = ("AccessDenied", "PermissionDenied", "NotAuthorized")


class Reason(StrEnum):
    """Why there is no position."""

    NO_NETWORK_MANAGER = "no-network-manager"
    NO_WIFI = "no-wifi"  # no such device
    WIFI_OFF = "wifi-off"
    DENIED = "denied"  # the system does not let the app scan
    # Of the server, from the Locator.
    OFFLINE = "offline"
    SERVER = "server"
    REFUSED = "refused"


class ScanError(Exception):
    def __init__(self, reason):
        super().__init__(reason.value)
        self.reason = reason


class WifiScanner:
    """`bus`: a D-Bus connection for tests, normally the system bus."""

    def __init__(self, bus=None, timeout=SCAN_TIMEOUT):
        self._bus = bus
        self._timeout = timeout

    def scan(self, done):
        """Scan, then `done(Scan, None)` or `done(None, ScanError)` on the
        main loop. If the system or NetworkManager's rate limit refuses
        the scan, the last list is used. Returns an object with
        cancel(), after which `done` is not called."""
        return Run(self._steps(), done)

    def _steps(self):
        if self._bus is None:
            bus = yield system_bus
            if isinstance(bus, GLib.Error):
                raise ScanError(Reason.NO_NETWORK_MANAGER)
            self._bus = bus
        path, state = yield from self._device()
        wireless = _checked((yield self._all(path, WIRELESS)))
        # Before the scan overwrites it, the strength of the connected
        # access point is the station's, unless the last scan has just
        # ended (docs/positioning.md).
        before = wireless.get("ActiveAccessPoint", "/")
        station = None
        settled = not _ended_within(STATION, wireless.get("LastScan", -1))
        if state == _ACTIVATED and before != "/" and settled:
            answer = yield self._all(before, ACCESS_POINT)
            if not isinstance(answer, GLib.Error):
                station = answer[0].get("Strength")
        refused = yield from self._request(path, wireless.get("LastScan", -1))
        # Read again: the phone may have changed the access point.
        wireless = _checked((yield self._all(path, WIRELESS)))
        (paths,) = _checked((yield call(self._bus, NM, path, WIRELESS, "GetAllAccessPoints")))
        answers = yield together(self._all(each, ACCESS_POINT) for each in paths)
        # One that went out of reach meanwhile is an error: left out.
        found = {
            each: answer[0]
            for each, answer in zip(paths, answers, strict=True)
            if not isinstance(answer, GLib.Error)
        }
        read = station is not None and wireless.get("ActiveAccessPoint") == before
        if read and before in found:
            found[before] = {**found[before], "Strength": station}
        now = boottime()
        heard = (peer(each, now, read and key == before) for key, each in found.items())
        peers = tuple(filter(None, heard))
        if refused is Reason.DENIED and not peers:
            raise ScanError(refused)
        return Scan(peers)

    def _device(self):
        """The path and state of the Wi-Fi device to use: the connected
        one if there are several."""
        manager = _checked((yield self._all(NM_PATH, NM)))
        paths = manager.get("Devices", ())
        answers = yield together(self._all(each, DEVICE) for each in paths)
        states = [
            (answer[0].get("State", 0), path)
            for path, answer in zip(paths, answers, strict=True)
            if not isinstance(answer, GLib.Error) and answer[0].get("DeviceType") == _WIFI
        ]
        if not states:
            raise ScanError(Reason.NO_WIFI)
        # Failed (120) and disconnecting (110) are the highest states.
        state, path = max(states, key=lambda each: (each[0] == _ACTIVATED, each[0]))
        if not manager.get("WirelessEnabled", True) or state < _DISCONNECTED:
            raise ScanError(Reason.WIFI_OFF)
        return path, state

    def _request(self, path, last_scan):
        """Ask for a scan and wait for its end. The Reason if it was
        refused, else None."""
        if _ended_within(FRESH, last_scan):
            return None
        finished = PropertyChange(self._bus, NM, path, WIRELESS, "LastScan")
        try:
            options = GLib.Variant("(a{sv})", ({},))
            answer = yield call(self._bus, NM, path, WIRELESS, "RequestScan", options)
            if isinstance(answer, GLib.Error):
                reason = _reason(answer)
                log.debug("scan refused: %s", _error_name(answer))
                return reason
            yield finished.wait(self._timeout)
            return None
        finally:
            finished.close()

    def _all(self, path, interface):
        argument = GLib.Variant("(s)", (interface,))
        return call(self._bus, NM, path, PROPERTIES, "GetAll", argument)


def _ended_within(seconds, last_scan):
    """`last_scan` is NetworkManager's: milliseconds, -1 for never."""
    return last_scan >= 0 and 0 <= boottime() - last_scan / 1000 < seconds


def _checked(answer):
    """The dictionary or tuple of an answer; ScanError for an error."""
    if isinstance(answer, GLib.Error):
        log.debug("NetworkManager: %s", _error_name(answer))
        raise ScanError(_reason(answer) or Reason.NO_NETWORK_MANAGER)
    if len(answer) == 1 and isinstance(answer[0], dict):
        return answer[0]
    return answer


def _error_name(error):
    return Gio.DBusError.get_remote_error(error) or f"{error.domain} {error.code}"


def _reason(error):
    return Reason.DENIED if _error_name(error).rpartition(".")[2] in _DENIED else None
