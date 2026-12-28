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
