"""Switches for development and screenshots (docs/dev-environment.md)."""

import os
import sys
from pathlib import Path

from semita.position import Locator


def server_address(kept):
    """The server to start with: `kept` in the settings, unless
    SEMITA_SERVER names another one. With
    SEMITA_DEMO, the path of this repository's folder tests/, the app plays
    the recorded answers itself and needs no network."""
    if folder := os.environ.get("SEMITA_DEMO"):
        sys.path.append(str(Path(folder).resolve().parent))
        from tests.recorded_server import serve

        return serve().url
    return os.environ.get("SEMITA_SERVER") or kept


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
