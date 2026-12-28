"""The files of the cache."""

import os
import time

from semita.api.cache import DiskCache


def only_file(cache):
    (path,) = cache.directory.iterdir()
    return path


def test_keeps_body_and_etag(tmp_path):
    cache = DiskCache(tmp_path / "new", 1000)
    assert cache.get("a") is None
    cache.put("a", b"one\ntwo\x00", '"tag"')
    entry = DiskCache(tmp_path / "new", 1000).get("a")
    assert (entry.body, entry.etag) == (b"one\ntwo\x00", '"tag"')
    assert abs(entry.checked - time.time()) < 60


def test_a_damaged_file_is_dropped(tmp_path):
    cache = DiskCache(tmp_path, 1000)
    for damage in (lambda data: data[:-1], lambda data: b"", lambda data: b"[]\nx"):
        cache.put("a", b"body", "t")
        path = only_file(cache)
        path.write_bytes(damage(path.read_bytes()))
        assert cache.get("a") is None
        assert not path.exists()


def test_reading_does_not_count_as_confirmed(tmp_path):
    cache = DiskCache(tmp_path, 1000)
    cache.put("a", b"body", "t")
    os.utime(only_file(cache), (1000, 1000))
    cache.get("a")
    assert cache.get("a").checked == 1000
    cache.confirm("a")
    assert cache.get("a").checked > 1000


def test_the_longest_unused_goes_first(tmp_path):
    cache = DiskCache(tmp_path, 2200)
    for number, key in enumerate("abc"):
        cache.put(key, b"x" * 500, "t")
        used = time.time() - 100 + number
        os.utime(cache._path(key), (used, used))
    cache.get("a")
    cache.put("d", b"x" * 500, "t")
    assert cache.get("b") is None
    assert all(cache.get(key) for key in "acd")
    assert cache.size() <= 2200


def test_clear(tmp_path):
    cache = DiskCache(tmp_path, 1000)
    cache.put("a", b"body", "t")
    cache.clear()
    assert cache.size() == 0
    assert cache.get("a") is None


def test_a_full_disk_is_no_error(tmp_path):
    (tmp_path / "file").write_text("in the way")
    cache = DiskCache(tmp_path / "file", 1000)
    cache.put("a", b"body", "t")
    assert cache.get("a") is None


def test_set_aside_and_restore_keep_newer_files(tmp_path):
    cache = DiskCache(tmp_path / "tiles", 10_000)
    cache.put("a", b"old", "")
    cache.put("b", b"b", "")
    cache.set_aside()
    assert cache.get("a") is None and cache.count() == 0
    cache.put("a", b"new", "")
    cache.restore()
    assert cache.get("a").body == b"new" and cache.get("b").body == b"b"
    cache.set_aside()
    cache.drop()
    cache.restore()
    assert cache.count() == 0
