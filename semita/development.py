"""Switches for development and screenshots (docs/dev-environment.md)."""

import os
import sys
from pathlib import Path

from semita.api import address
from semita.position import Locator

DEMO_NAME = "map.example.org"


def server_address(kept):
    """The server to start with: `kept` in the settings, unless
    SEMITA_SERVER names another one. With
    SEMITA_DEMO, the path of this repository's folder tests/, the app plays
    the server of an invented venue itself and needs no network."""
    if folder := os.environ.get("SEMITA_DEMO"):
        sys.path.append(str(Path(folder).resolve().parent))
        from tests.demo_server import serve

        return serve().url
    return os.environ.get("SEMITA_SERVER") or kept


def server_name(server):
    """What to call `server` on screen. The demo's port changes with each
    start."""
    return DEMO_NAME if os.environ.get("SEMITA_DEMO") else address.host(server)


def agreed():
    """An invented position of an invented venue needs no consent."""
    return bool(os.environ.get("SEMITA_DEMO") and os.environ.get("SEMITA_POSITION"))


def tile_fetch(client):
    """The `fetch` of the map. SEMITA_SYNTHETIC_TILES=1 draws the tiles
    instead of loading them; only in the source tree."""
    if os.environ.get("SEMITA_SYNTHETIC_TILES"):
        from tests.synthetic_tiles import tile_reply

        return tile_reply
    return client.tile_reply


def locator(client):
    """The Locator of a window. SEMITA_POSITION plays an invented position
    or a problem; only in the source tree."""
    if what := os.environ.get("SEMITA_POSITION"):
        from tests import fake_position

        return fake_position.locator(client, what)
    return Locator(client)
