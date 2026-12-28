"""What is kept for the whole app, and the check of a server's address."""

import pytest

from semita.api import DEFAULT_ADDRESS, Client
from semita.settings import SettingsFile
from semita.venue.server_check import NoServer, checked_client
from tests import recorded_server


@pytest.fixture(autouse=True)
def folders(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    return tmp_path


def test_settings_survive_a_restart():
    settings = SettingsFile()
    assert (settings.style, settings.server) == ("system", DEFAULT_ADDRESS)
    settings.style = "dark"
    settings.server = "https://39c3.c3nav.de"
    again = SettingsFile()
    assert (again.style, again.server) == ("dark", "https://39c3.c3nav.de")


def test_the_default_server_is_not_written_down(folders):
    settings = SettingsFile()
    settings.server = DEFAULT_ADDRESS
    assert DEFAULT_ADDRESS not in (folders / "config/semita/settings.json").read_text()


@pytest.mark.parametrize("kept", ["http://example.org", "::", 5, None, []])
def test_a_damaged_address_is_the_default(kept):
    settings = SettingsFile()
    settings._settings.server = kept
    assert settings.server == DEFAULT_ADDRESS


def test_a_map_server_is_found_by_its_address():
    server = recorded_server.serve()
    client = checked_client(f"{server.url}/")
    assert isinstance(client, Client) and client.server == server.url
    server.stop()


def test_other_servers_are_told_apart(server):
    def problem(text=None):
        with pytest.raises(NoServer) as raised:
            checked_client(text or server.url)
        return str(raised.value)

    assert problem("http://example.org") == "Use an address with https"
    for broken in ("http://[", "https://[::1", "https://℀.com"):
        assert problem(broken) == "This is not an address"
    assert "no c3nav map" in problem()  # 404
    server.api("map/settings/", {"anything": 1})
    assert "no c3nav map" in problem()  # no bounds
    server.api("map/bounds/", ["other"])
    assert "no c3nav map" in problem()
    server.api("map/settings/", {}, status=403, etag="")
    assert "does not let" in problem()
    server.stop()
    assert "Nothing answers" in problem()
