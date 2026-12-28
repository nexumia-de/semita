"""Recorded server answers and the application, without network."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
# Appended: scripts/check.sh puts the pinned toolkit first (PYTHONPATH).
sys.path.append(str(ROOT.parent / "phosh-toolkit" / "lib"))
FIXTURES = ROOT / "tests" / "fixtures" / "40c3"


@pytest.fixture
def recorded():
    """recorded("levels") → the recorded answer as Python data."""

    def load(name):
        return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))

    return load


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    """The registered application; D-Bus takes only one per process."""
    from gi.repository import Gio, GLib

    from semita import main

    # What's New keeps the last version here; not in the developer's home.
    with pytest.MonkeyPatch.context() as patch:
        data = str(tmp_path_factory.mktemp("data"))
        patch.setattr(GLib, "get_user_data_dir", lambda: data)
        application = main.Application()
    application.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
    application.register()
    return application


@pytest.fixture
def server():
    """A stand-in for the c3nav server on localhost."""
    from tests.local_server import LocalServer

    local = LocalServer()
    yield local
    local.stop()


@pytest.fixture
def client(server, tmp_path, monkeypatch):
    """A semita.api.Client for `server` with an empty cache."""
    from semita.api import Client

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    return Client(server.url, "en")
