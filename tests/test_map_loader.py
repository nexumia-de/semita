"""The tile loader with its caches; textures are plain bytes here."""

import threading
import time

import pytest

from semita.api.fetch import Reply
from semita.map import loader
from semita.map.tiles import Tile

TILES = [Tile(2, 0, x, -1) for x in range(12)]


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


class Server:
    """Answers with the URL, or as `errors` says; counts requests."""

    def __init__(self):
        self.asked = []
        self.renewed = []
        self.errors = {}
        self.live = True
        self.open = threading.Event()
        self.open.set()

    def fetch(self, url, renew):
        self.asked.append(url)
        if renew:
            self.renewed.append(url)
        self.open.wait(5)
        if url in self.errors:
            raise self.errors[url]
        return Reply(url.encode(), self.live)


class NotFound(Exception):
    status = 404


@pytest.fixture
def server():
    return Server()


def make(server, **options):
    def decode(data):
        return data.decode()

    return loader.TileLoader(server.fetch, url, decode, lambda: None, **options)


def url(tile):
    return f"t{tile.x}"


def until(condition):
    end = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < end, "nothing happened"
        time.sleep(0.005)


def settle(load):
    """Until no thread works on a tile and none can start."""

    def idle():
        with load._work:
            return not load._active and load._next()[0] is None

    until(idle)


def test_loads_once_and_keeps(server):
    load = make(server)
    load.request(TILES[:3])
    until(lambda: all(load.get(tile) for tile in TILES[:3]))
    load.request(TILES[:2])
    settle(load)
    assert load.get(TILES[0]) == "t0"
    assert sorted(server.asked) == ["t0", "t1", "t2"]


def test_requests_that_left_the_view_are_not_sent(server):
    server.open.clear()
    load = make(server)
    load.request(TILES[:8])
    until(lambda: len(server.asked) == loader.WORKERS)
    load.request(TILES[8:10])
    server.open.set()
    until(lambda: load.get(TILES[8]) and load.get(TILES[9]))
    settle(load)
    # The first four had started; their answers are not wasted.
    assert sorted(server.asked) == ["t0", "t1", "t2", "t3", "t8", "t9"]
    assert load.get(TILES[0])


def test_a_failed_tile_waits_longer_each_time(server):
    clock = Clock()
    server.errors["t0"] = OSError()
    load = make(server, clock=clock)

    def asked_after(seconds):
        clock.now += seconds
        load.request(())
        load.request(TILES[:1])
        settle(load)
        return len(server.asked)

    assert asked_after(0) == 1
    assert asked_after(loader.FIRST_RETRY - 0.1) == 1
    assert asked_after(0.2) == 2
    assert asked_after(loader.FIRST_RETRY + 0.1) == 2
    server.errors.clear()
    assert asked_after(loader.FIRST_RETRY) == 3
    assert load.get(TILES[0]) == "t0"


def test_retries_by_itself(server, monkeypatch):
    monkeypatch.setattr(loader, "FIRST_RETRY", 0.05)
    server.errors["t0"] = OSError()
    load = make(server)
    load.request(TILES[:1])
    until(lambda: len(server.asked) == 2)
    server.errors.clear()
    until(lambda: load.get(TILES[0]))


def test_retry_now_ends_the_pause(server):
    server.errors["t0"] = OSError()
    load = make(server, clock=Clock())
    load.request(TILES[:1])
    settle(load)
    server.errors.clear()
    load.retry_now()
    until(lambda: load.get(TILES[0]))


def test_an_old_copy_is_shown_and_asked_for_again(server):
    clock = Clock()
    server.live = False
    load = make(server, clock=clock)
    load.request(TILES[:1])
    settle(load)
    assert load.get(TILES[0]) == "t0"
    assert len(server.asked) == 1
    server.live = True
    clock.now += loader.FIRST_RETRY
    for _ in range(3):
        load.request(())
        load.request(TILES[:1])
        settle(load)
    assert len(server.asked) == 2


def test_the_first_failure_is_told(server):
    server.errors["t0"] = OSError()
    ready = []
    load = loader.TileLoader(server.fetch, url, bytes, lambda: ready.append(1))
    load.request(TILES[:1])
    until(lambda: ready)
    assert load.failing(TILES[0]) and not load.failing(TILES[1])


def test_a_missing_tile_is_not_asked_for_again(server):
    clock = Clock()
    server.errors["t0"] = NotFound()
    load = make(server, clock=clock)
    load.request(TILES[:1])
    settle(load)
    clock.now += 10_000
    load.request(TILES[:2])
    settle(load)
    assert server.asked == ["t0", "t1"]


def test_the_oldest_textures_go(server, monkeypatch):
    monkeypatch.setattr(loader, "MEMORY", 3)
    load = make(server)
    for tile in TILES[:5]:
        load.request([tile])
        until(lambda tile=tile: load.get(tile))
    assert [load.get(tile) for tile in TILES[:5]] == [None, None, "t2", "t3", "t4"]


def test_a_reload_shows_the_old_tile_until_the_new_one_is_there(server):
    load = make(server)
    load.request(TILES[:1])
    until(lambda: load.get(TILES[0]))
    server.open.clear()
    load.reload()
    until(lambda: len(server.asked) == 2)
    assert load.get(TILES[0]) == "t0"
    server.open.set()


def test_an_outdated_404_does_not_mark_a_tile_as_missing(server):
    server.errors["t0"] = NotFound()
    server.open.clear()
    load = make(server)
    load.request(TILES[:1])
    until(lambda: server.asked)
    load.reload()
    answer = server.fetch

    def fetch(url, renew):
        server.errors.clear()
        return answer(url, renew)

    load._fetch = fetch
    server.open.set()
    until(lambda: load.get(TILES[0]))


def test_after_a_reload_every_tile_is_asked_for_past_the_cache_once(server):
    load = make(server)
    load.request(TILES[:1])
    settle(load)
    load.reload()
    settle(load)
    load.request(TILES[:2])
    settle(load)
    load.request(TILES[:1])
    settle(load)
    assert server.asked == ["t0", "t0", "t1"]
    assert server.renewed == ["t0", "t1"]
