"""Asking with the ETag, falling back to the copy, waiting after errors."""

import pytest
from phosh_toolkit import http

from semita import USER_AGENT
from semita.api import NotFound, Offline, Refused, ServerError
from semita.api.backoff import Backoff
from semita.api.cache import DiskCache
from semita.api.fetch import Fetcher


@pytest.fixture
def fetcher(tmp_path):
    return Fetcher(http.Client(USER_AGENT), DiskCache(tmp_path / "cache", 100000))


@pytest.fixture
def url(server):
    server.answers["GET /a"] = (200, b"one", {"ETag": '"1"'})
    return f"{server.url}/a"


def test_unchanged_data_is_not_sent_again(fetcher, server, url):
    assert fetcher.online(url) is None
    assert fetcher.fetch(url) == b"one"
    assert fetcher.fetch(url) == b"one"
    first, second = (headers for _line, headers, _body in server.requests)
    assert "if-none-match" not in first
    assert second["if-none-match"] == '"1"'
    assert first["user-agent"] == USER_AGENT
    server.answers["GET /a"] = (200, b"two", {"ETag": '"2"'})
    assert fetcher.fetch(url) == b"two"
    assert fetcher.stored(url) == b"two"
    assert fetcher.online(url)


def test_a_fresh_copy_is_used_without_asking(fetcher, server, url):
    fetcher.fetch(url)
    assert fetcher.fetch(url, max_age=60) == b"one"
    assert fetcher.stored(url, max_age=60) == b"one"
    assert fetcher.stored(url, max_age=0) is None
    assert len(server.requests) == 1


def test_languages_do_not_mix(fetcher, url):
    fetcher.fetch(url, {"Accept-Language": "de"})
    assert fetcher.stored(url, {"Accept-Language": "en"}) is None


def test_offline_gives_the_copy(fetcher, server, url):
    fetcher.fetch(url)
    server.stop()
    reply = fetcher.get(url)
    assert (reply.value, reply.live) == (b"one", False)
    assert fetcher.online(url) is False
    with pytest.raises(Offline):
        fetcher.fetch(f"{server.url}/b")


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        ((500, b"<h1>Error</h1>", {"Content-Type": "text/html"}), ServerError),
        ((502, b"bad gateway", {}), ServerError),
        ((429, b"", {}), ServerError),
        ((304, b"", {}), ServerError),
        ((200, b"<html>Sign in", {"Content-Type": "text/html"}), Offline),
        ((404, {"detail": "Object not found."}, {}), NotFound),
        ((401, {"detail": "Invalid API key."}, {}), Refused),
        ((403, {"detail": "readonly"}, {}), Refused),
    ],
)
def test_errors(fetcher, server, url, answer, error):
    server.answers["GET /bad"] = answer
    with pytest.raises(error):
        fetcher.fetch(f"{server.url}/bad")
    assert fetcher.stored(f"{server.url}/bad") is None


def test_a_place_that_is_gone_leaves_the_cache(fetcher, server, url):
    fetcher.fetch(url)
    del server.answers["GET /a"]
    with pytest.raises(NotFound):
        fetcher.fetch(url)
    assert fetcher.stored(url) is None


def test_an_unreadable_answer_does_not_replace_the_copy(fetcher, server, url):
    server.answers["GET /a"] = (200, b"1", {"ETag": '"1"'})
    assert fetcher.get(url, parse=int).value == 1
    server.answers["GET /a"] = (200, b"broken", {"ETag": '"2"'})
    assert fetcher.get(url, parse=int).value == 1
    assert fetcher.stored(url) == b"1"


def test_an_unreadable_copy_is_dropped(fetcher, server, url):
    fetcher.fetch(url)
    server.answers["GET /a"] = (200, b"1", {"ETag": '"1"'})
    assert fetcher.get(url, parse=int).value == 1


def test_a_failing_server_is_left_alone(fetcher, server, url):
    server.answers["GET /a"] = (503, b"", {})
    for _ in range(5):
        with pytest.raises(ServerError):
            fetcher.fetch(url)
    assert len(server.requests) == 2
    server.answers["GET /a"] = (200, b"one", {})
    fetcher.backoff.reset()
    assert fetcher.fetch(url) == b"one"


def test_pauses_double_up_to_a_minute():
    now = [100.0]
    backoff = Backoff(lambda: now[0])
    error = Offline("gone")
    backoff.failed("a", backoff.started(), error)
    assert backoff.error("a") is None
    pauses = []
    for _ in range(7):
        early = now[0] - 1
        backoff.failed("a", backoff.started(), error)
        assert backoff.error("a") is error
        assert backoff.error("b") is None
        begin = now[0]
        backoff.failed("a", early, error)  # was already running
        while backoff.error("a"):
            now[0] += 1
        pauses.append(now[0] - begin)
    assert pauses == [2, 4, 8, 16, 32, 60, 60]
    backoff.succeeded("a")
    backoff.failed("a", backoff.started(), error)
    assert backoff.error("a") is None


def test_too_many_requests_pause_at_once():
    backoff = Backoff(lambda: 0.0)
    backoff.failed("a", 0.0, ServerError("slow down", 429))
    assert backoff.error("a")


def test_contact_is_shared_by_fetchers_of_a_server(fetcher, tmp_path, server, url):
    other = Fetcher(http.Client(USER_AGENT), DiskCache(tmp_path / "tiles", 1000), fetcher.backoff)
    other.fetch(url)
    assert fetcher.online(url)
    server.stop()
    other.fetch(url)
    assert fetcher.online(url) is False
