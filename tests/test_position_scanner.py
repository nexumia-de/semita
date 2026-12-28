"""The Wi-Fi scan against a stand-in for NetworkManager on a private bus."""

from types import SimpleNamespace

import pytest
from gi.repository import Gio, GLib
from phosh_toolkit.testing import run_until

from semita.position.access_points import MAX_AGE, boottime, connected_dbm, dbm, peer
from semita.position.scanner import STATION, WifiScanner
from tests.fake_network_manager import NM, WLAN, FakeNetworkManager, connect


@pytest.fixture(scope="module")
def bus_address():
    # Not Gio.TestDBus: it changes the environment of the whole process.
    launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_PIPE)
    daemon = launcher.spawnv(["dbus-daemon", "--session", "--nofork", "--print-address"])
    line, _length = Gio.DataInputStream.new(daemon.get_stdout_pipe()).read_line_utf8(None)
    yield line
    daemon.force_exit()
    daemon.wait(None)


@pytest.fixture
def manager(bus_address):
    fake = FakeNetworkManager(bus_address)
    yield fake
    fake.close()


def scan(manager, timeout=5):
    results = []
    WifiScanner(manager.client, timeout).scan(lambda *result: results.append(result))
    run_until(lambda: results)
    ((found, error),) = results
    return found, getattr(error, "reason", error)


@pytest.mark.parametrize("level", range(-100, -39))
def test_strength_to_dbm(level):
    # nm_wifi_utils_level_to_quality()
    strength = 100 - int(100 * (-40 - level) / 60)
    assert abs(dbm(strength) - level) <= 1


@pytest.mark.parametrize("level", range(-90, -19))
def test_connected_strength_to_dbm(level):
    # nl80211_xbm_to_percent()
    assert connected_dbm(120 + level) == level


def test_connected_strength_of_a_scan():
    assert connected_dbm(29) == dbm(29)


def test_access_point_values():
    properties = {
        "HwAddress": "02:00:00:00:00:AB",
        "Ssid": list(b"40C3"),
        "Strength": 67,
        "Frequency": 5180,
        "LastSeen": 100,
    }
    assert peer(properties, 104).to_json() == {
        "bssid": "02:00:00:00:00:ab",
        "ssid": "40C3",
        "rssi": -60,
        "frequency": 5180,
        "moved_since": 6.0,
    }
    # LastSeen is in whole seconds and can be ahead.
    assert peer(properties, 99.5).moved_since == 0
    assert peer(properties, 101 + MAX_AGE) is None
    for change in (
        {"LastSeen": -1},
        {"Ssid": []},
        {"Ssid": [0xFF]},
        {"HwAddress": ""},
        {"Strength": None},
    ):
        assert peer({**properties, **change}, 104) is None
    assert "frequency" not in peer({**properties, "Frequency": 0}, 104).to_json()


def test_scan(manager):
    manager.add_device(f"{WLAN}1", kind=1)
    manager.add_device()
    manager.add_access_point(1, "40C3", 67, connected=True)
    manager.add_access_point(2, "Neighbour")
    manager.add_access_point(3, "40C3", age=MAX_AGE + 5)
    found, error = scan(manager)
    assert error is None
    assert [(p.bssid, p.ssid, p.rssi) for p in found.peers] == [
        ("02:00:00:00:00:01", "40C3", -53),
        ("02:00:00:00:00:02", "Neighbour", -70),
    ]
    assert len(found.of(("40C3",))) == 1
    assert "40C3" not in repr(found)
    # Just scanned: no second one.
    scan(manager)
    assert manager.calls.count("RequestScan") == 1


def test_station_strength_is_read_before_the_scan(manager):
    manager.slow = True
    manager.add_device()
    manager.add_access_point(1, "40C3", 60, connected=True)
    results = []
    WifiScanner(manager.client).scan(lambda *result: results.append(result))
    run_until(lambda: "RequestScan" in manager.calls)
    # The scan writes its own scale over it.
    manager.add_access_point(1, "40C3", 90, connected=True)
    manager.finish_scan()
    run_until(lambda: results)
    assert [p.rssi for p in results[0][0].peers] == [-60]


@pytest.mark.parametrize(("age", "rssi"), [(5, -46), (STATION + 1, -60)])
def test_strength_soon_after_a_scan_is_on_the_scan_scale(manager, age, rssi):
    manager.slow = True
    manager.add_device()
    manager.add_access_point(1, "40C3", 60, connected=True)
    ended = int((boottime() - age) * 1000)
    manager.add(WLAN, f"{NM}.Device.Wireless", LastScan=("x", ended))
    results = []
    WifiScanner(manager.client).scan(lambda *result: results.append(result))
    run_until(lambda: "RequestScan" in manager.calls)
    manager.add_access_point(1, "40C3", 90, connected=True)
    manager.finish_scan()
    run_until(lambda: results)
    assert [p.rssi for p in results[0][0].peers] == [rssi]


def test_a_fresh_list_is_on_the_scan_scale(manager):
    manager.add_device()
    manager.add_access_point(1, "40C3", 67, connected=True)
    manager.finish_scan()
    assert [p.rssi for p in scan(manager)[0].peers] == [-60]
    assert "RequestScan" not in manager.calls


def test_not_connected_is_the_scan_scale(manager):
    manager.add_device(state=50)
    manager.add_access_point(1, "40C3", 67, connected=True)
    assert [p.rssi for p in scan(manager)[0].peers] == [-60]


def test_waits_for_the_end_of_the_scan(manager):
    manager.slow = True
    manager.add_device(state=30)
    results = []
    WifiScanner(manager.client).scan(lambda *result: results.append(result))
    run_until(lambda: "RequestScan" in manager.calls)
    manager.add_access_point(1, "40C3")
    assert "GetAllAccessPoints" not in manager.calls and not results
    manager.finish_scan()
    run_until(lambda: results)
    assert len(results[0][0].peers) == 1


def test_uses_the_last_list_when_no_scan_ends(manager):
    manager.slow = True
    manager.add_device()
    manager.add_access_point(1, "40C3")
    assert len(scan(manager, timeout=0.05)[0].peers) == 1


@pytest.mark.parametrize("name", ["NotAllowed", "PermissionDenied"])
def test_uses_the_last_list_when_the_scan_is_refused(manager, name):
    manager.errors["RequestScan"] = f"{NM}.Device.{name}"
    manager.add_device()
    manager.add_access_point(1, "40C3")
    assert len(scan(manager)[0].peers) == 1


def test_denied_without_a_list(manager):
    manager.errors["RequestScan"] = f"{NM}.PermissionDenied"
    manager.add_device()
    assert scan(manager) == (None, "denied")


def test_no_access_to_the_bus_name(manager):
    manager.errors["GetAll"] = "org.freedesktop.DBus.Error.AccessDenied"
    assert scan(manager) == (None, "denied")


def test_no_wifi_device(manager):
    assert scan(manager) == (None, "no-wifi")
    manager.add_device(f"{WLAN}1", kind=1)
    assert scan(manager) == (None, "no-wifi")


def test_wifi_off(manager):
    manager.add_device(state=20)
    assert scan(manager) == (None, "wifi-off")
    manager.add_device(state=100)
    manager.add("/org/freedesktop/NetworkManager", NM, WirelessEnabled=("b", False))
    assert scan(manager) == (None, "wifi-off")
    assert "RequestScan" not in manager.calls


def test_no_network_manager(bus_address):
    client = connect(bus_address)
    assert scan(SimpleNamespace(client=client)) == (None, "no-network-manager")
    client.close_sync(None)


def test_no_system_bus(monkeypatch):
    from semita.position import scanner

    monkeypatch.setattr(
        scanner, "system_bus", lambda resume, _cancellable: resume(GLib.Error("no bus"))
    )
    results = []
    WifiScanner().scan(lambda *result: results.append(result))
    assert results[0][1].reason == "no-network-manager"


def test_cancel(manager):
    manager.slow = True
    manager.add_device()
    results = []
    run = WifiScanner(manager.client, 0.05).scan(lambda *result: results.append(result))
    run_until(lambda: "RequestScan" in manager.calls)
    run.cancel()
    manager.finish_scan()
    # Another one started later is through: the cancelled one is not coming.
    scan(manager)
    assert not results
    assert manager.calls.count("GetAllAccessPoints") == 1
