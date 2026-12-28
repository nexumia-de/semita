"""The tile loader with its caches; textures are plain bytes here."""

import threading
import time

import pytest

from semita.map import loader
from semita.map.disk_cache import DiskCache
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
        self.errors = {}
        self.open = threading.Event()
        self.open.set()

    def fetch(self, url):
        self.asked.append(url)
        self.open.wait(5)
        if url in self.errors:
            raise self.errors[url]
        return url.encode()


class NotFound(Exception):
    status = 404


@pytest.fixture
def server():
    return Server()


def make(server, **options):
    def decode(data):
        if data == b"damaged":
            raise ValueError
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


def test_an_absent_server_is_left_alone(server):
    clock = Clock()
    server.errors = {url(tile): OSError() for tile in TILES}
    load = make(server, clock=clock)
    load.request(TILES)
    settle(load)
    # What was on its way when the fourth failure came may still arrive.
    assert len(server.asked) < loader.AWAY + loader.WORKERS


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


def test_fresh_tiles_come_from_disk(server, tmp_path):
    disk = DiskCache(tmp_path)
    disk.put(TILES[0], 0, b"kept")
    load = make(server, disk=disk)
    load.request(TILES[:2])
    until(lambda: load.get(TILES[0]) and load.get(TILES[1]))
    settle(load)
    assert load.get(TILES[0]) == "kept"
    assert server.asked == ["t1"]
    until(lambda: disk.get(TILES[1], 0))


def test_old_tiles_from_disk_serve_while_offline(server, tmp_path):
    disk = DiskCache(tmp_path, max_age=-1)
    for tile in TILES:
        disk.put(tile, 0, b"kept")
    server.errors = {url(tile): OSError() for tile in TILES}
    load = make(server, disk=disk, clock=Clock())
    load.request(TILES)
    settle(load)
    assert all(load.get(tile) == "kept" for tile in TILES)


def test_a_damaged_file_is_replaced(server, tmp_path):
    disk = DiskCache(tmp_path)
    disk.put(TILES[0], 0, b"damaged")
    load = make(server, disk=disk)
    load.request(TILES[:1])
    until(lambda: load.get(TILES[0]) == "t0")
    until(lambda: disk.get(TILES[0], 0) == (b"t0", True))


def test_disk_limit_removes_the_oldest(tmp_path):
    clock = Clock()
    disk = DiskCache(tmp_path, limit=1000, clock=clock)
    for tile in TILES[:11]:
        clock.now += 1
        disk.put(tile, 0, b"x" * 100)
    kept = [bool(disk.get(tile, 0)) for tile in TILES[:11]]
    assert kept == [False] * 2 + [True] * 9


def test_disk_age(tmp_path):
    clock = Clock()
    disk = DiskCache(tmp_path, max_age=60, clock=clock)
    disk.put(TILES[0], 0, b"a")
    assert disk.get(TILES[0], 0) == (b"a", True)
    assert disk.get(TILES[0], 1) is None
    clock.now += 30
    disk.expire()
    assert disk.get(TILES[0], 0) == (b"a", False)


def test_a_folder_that_cannot_be_written(tmp_path):
    (tmp_path / "file").write_text("")
    DiskCache(tmp_path / "file").put(TILES[0], 0, b"a")
