"""The states of the Locator, with a scanner and a client that answer
what the test says."""

import threading
from types import SimpleNamespace

import pytest
from phosh_toolkit.testing import run_until

from semita.api import NotFound, Offline, Refused, ServerError
from semita.api.models import Location
from semita.api.position import Position, WifiPeer
from semita.position import Locator, Pace, Reason, State
from semita.position.access_points import Scan
from semita.position.networks import (
    MAX_RETRY,
    NONE_NAMED_RETRY,
    RETRY,
    EventNetworks,
)
from semita.position.scanner import ScanError

EVENT = WifiPeer("02:00:00:00:00:01", "40C3", -60)
HOME = WifiPeer("02:00:00:00:00:02", "Home", -50)


class Scanner:
    def __init__(self):
        self.result = (Scan((EVENT, HOME)), None)
        self.count = self.cancelled = 0
        self.held = None  # a list keeps the callbacks

    def scan(self, done):
        self.count += 1
        if self.held is None:
            done(*self.result)
        else:
            self.held.append(done)
        return self

    def cancel(self):
        self.cancelled += 1


class Client:
    def __init__(self, answer):
        self.answer = answer
        self.names = ("40C3",)
        self.disk = None
        self.asked = 0
        self.sent = []
        self.gate = threading.Event()
        self.gate.set()

    def wifi_names(self, stored=False):
        if stored:
            return self.disk
        self.asked += 1
        return _give(self.names)

    def locate(self, peers):
        self.sent.append(peers)
        self.gate.wait(5)
        return _give(self.answer)


def _give(value):
    if isinstance(value, Exception):
        raise value
    return value


@pytest.fixture
def world(recorded):
    """A Locator that never scans a second time by itself."""
    client = Client(Position(Location.parse(recorded("location_custom")), 4.5))
    now = SimpleNamespace(time=1000.0)
    scanner = Scanner()
    locator = Locator(client, scanner=scanner, clock=lambda: now.time)
    states = []
    locator.connect("state-changed", lambda it: states.append((it.state, it.reason)))
    yield SimpleNamespace(client=client, now=now, scanner=scanner, locator=locator, states=states)
    locator.stop()


def again(world):
    """One more round, long after the last."""
    world.now.time += 10
    count = world.scanner.count
    world.locator.refresh()
    run_until(lambda: world.scanner.count > count and world.locator._round is None)


def test_nothing_happens_before_start(world):
    world.locator.refresh()
    world.locator.set_visible(False)
    world.locator.set_visible(True)
    assert world.locator._timer == 0
    assert (world.locator.state, world.scanner.count) == (State.OFF, 0)


def test_located(world):
    fixes = []
    world.locator.connect("fix-changed", lambda it: fixes.append(it.fix))
    world.locator.start()
    world.locator.start()
    assert world.locator.state is State.SEARCHING
    run_until(lambda: world.locator.state is State.LOCATED)
    fix = world.locator.fix
    assert (fix.level, fix.x, fix.y, fix.precision, fix.time) == (2, 262.84, 230.82, 4.5, 1000)
    assert fix.location.title == "Near Attraktor"
    assert repr(fix) == "Fix()"
    # Only the network of the event.
    assert world.client.sent == [[EVENT]]
    world.locator.stop()
    assert (world.locator.state, world.locator.fix) == (State.OFF, None)
    assert fixes == [fix, None]
    assert [state for state, _reason in world.states] == ["searching", "located", "off"]


def test_nothing_is_sent_away_from_the_event(world):
    world.scanner.result = (Scan((HOME,)), None)
    world.locator.start()
    run_until(lambda: world.locator.state is State.NOT_AT_VENUE)
    assert world.client.sent == []


def test_unknown_position_goes_on_searching(world):
    world.client.answer = None
    world.locator.start()
    run_until(lambda: world.client.sent and world.locator._round is None)
    assert world.locator.state is State.SEARCHING


@pytest.mark.parametrize(
    "error, reason",
    [
        (Offline("x"), Reason.OFFLINE),
        (ServerError("x"), Reason.SERVER),
        (Refused("x", 403), Reason.REFUSED),
    ],
)
def test_server_errors(world, error, reason):
    world.client.answer = error
    world.locator.start()
    run_until(lambda: world.locator.state is State.UNAVAILABLE)
    assert world.locator.reason is reason
    assert world.locator._pace.interval >= 20


def test_scan_error_and_recovery(world):
    good = world.scanner.result
    world.scanner.result = (None, ScanError(Reason.WIFI_OFF))
    world.locator.start()
    run_until(lambda: world.locator.state is State.UNAVAILABLE)
    assert world.locator.reason is Reason.WIFI_OFF
    world.scanner.result = good
    again(world)
    assert (world.locator.state, world.locator.reason) == (State.LOCATED, None)


def test_position_outlives_a_failure_until_it_is_old(world):
    world.locator._keep = 1
    world.locator.start()
    run_until(lambda: world.locator.fix)
    world.client.answer = Offline("x")
    again(world)
    assert world.locator.state is State.LOCATED
    run_until(lambda: world.locator.fix is None)
    assert world.states[-1] == (State.UNAVAILABLE, Reason.OFFLINE)


def test_answer_after_stop_is_dropped(world):
    world.client.gate.clear()
    world.locator.start()
    run_until(lambda: world.client.sent)
    world.locator.stop()
    world.client.answer, old = None, world.client.answer
    world.locator.start()
    run_until(lambda: world.scanner.count == 2)
    world.client.answer = old
    world.client.gate.set()
    run_until(lambda: len(world.client.sent) == 2 and world.locator._round is None)
    assert [state for state, _reason in world.states].count("located") == 1


def test_hidden_map_neither_scans_nor_asks(world):
    world.scanner.held = []
    world.locator.start()
    run_until(lambda: world.scanner.held)
    world.locator.set_visible(False)
    assert world.scanner.cancelled == 1
    world.scanner.held[0](*world.scanner.result)
    assert world.locator._round is None and world.locator._timer == 0
    world.locator.refresh()
    assert world.locator._timer == 0
    world.scanner.held = None
    world.now.time += 10
    world.locator.set_visible(True)
    run_until(lambda: world.locator.fix)
    # The phone slept: the position is too old to be shown.
    world.locator.set_visible(False)
    world.now.time += 100
    world.scanner.held = []
    world.locator.set_visible(True)
    assert (world.locator.fix, world.locator.state) == (None, State.SEARCHING)


def test_listener_may_stop_the_locator(world):
    world.locator.connect("fix-changed", lambda it: it.stop())
    world.locator.start()
    run_until(lambda: world.scanner.count and world.locator.state is State.OFF)
    assert world.locator._timer == 0 and world.locator._expiry == 0


def test_repeats_by_itself(world):
    world.locator._pace = Pace(fastest=0.02, settled=0.05)
    world.locator._clock = lambda: 0
    world.locator.start()
    run_until(lambda: len(world.client.sent) >= 3)


def test_pace():
    pace = Pace(8, 30, 60)
    intervals = []
    # Standing still, a step of 2 m, slow walking away, another level.
    for place in [(1, 0, 0), (1, 0, 2), (1, 0, 0), (1, 0, 4), (1, 0, 6), (1, 0, 6), (2, 0, 6)]:
        pace.found(*place)
        intervals.append(pace.interval)
    assert intervals == [8, 16, 30, 30, 8, 16, 8]
    pace.missed()
    assert pace.interval == 16
    pace.missed(20)
    pace.missed()
    assert pace.interval == 60
    pace.reset()
    pace.missed(20)
    assert pace.interval == 20


@pytest.fixture
def names():
    now = SimpleNamespace(time=1000)
    client = Client(None)
    networks = EventNetworks(client, lambda: now.time)
    scan = Scan((EVENT, HOME))
    return SimpleNamespace(now=now, client=client, peers=lambda: networks.peers(scan))


def test_only_named_networks_and_asked_once(names):
    assert names.peers() == [EVENT]
    names.now.time += 10**6
    assert names.peers() == [EVENT]
    assert names.client.asked == 1


@pytest.mark.parametrize("error", [ServerError("x", 502), Refused("x", 403), NotFound("x", 404)])
def test_failed_page_is_retried_with_backoff(names, error):
    names.client.names = error
    delays = [RETRY, 2 * RETRY, 4 * RETRY, 8 * RETRY, MAX_RETRY, MAX_RETRY]
    for count, delay in enumerate(delays, 1):
        with pytest.raises(type(error)):
            names.peers()
        names.now.time += delay - 1
        with pytest.raises(type(error)):
            names.peers()
        assert names.client.asked == count
        names.now.time += 1
    names.client.names = ("40C3",)
    assert names.peers() == [EVENT]


def test_offline_is_asked_again_at_once(names):
    names.client.names = Offline("x")
    for _ in range(2):
        with pytest.raises(Offline):
            names.peers()
    assert names.client.asked == 2


@pytest.mark.parametrize("error", [Offline("x"), ServerError("x", 502)])
def test_failed_page_uses_the_names_from_disk(names, error):
    names.client.names = error
    names.client.disk = ("40C3",)
    assert names.peers() == [EVENT]


def test_no_network_named(names):
    names.client.names = ()
    names.client.disk = ("40C3",)
    with pytest.raises(ServerError):
        names.peers()
    names.client.names = ("40C3",)
    with pytest.raises(ServerError):
        names.peers()
    names.now.time += NONE_NAMED_RETRY
    assert names.peers() == [EVENT]


@pytest.mark.parametrize("answer", [ServerError("x", 502), ()])
def test_unknown_names_send_nothing(world, answer):
    world.client.names = answer
    world.locator.start()
    run_until(lambda: world.locator.state is State.UNAVAILABLE)
    assert world.locator.reason is Reason.SERVER
    assert world.client.sent == []
