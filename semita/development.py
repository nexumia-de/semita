"""Switches for development and screenshots (docs/dev-environment.md)."""

import os
import sys
from datetime import datetime
from pathlib import Path

from semita.api import address
from semita.position import Locator
from semita.schedule import sources

DEMO_NAME = "map.example.org"
_demo_servers = set()  # addresses of the invented venue in this run


def server_address(kept):
    """The server to start with: `kept` in the settings, unless
    SEMITA_SERVER names another one. With
    SEMITA_DEMO, the path of this repository's folder tests/, the app plays
    the server of an invented venue itself and needs no network."""
    if folder := os.environ.get("SEMITA_DEMO"):
        sys.path.append(str(Path(folder).resolve().parent))
        from tests.demo_server import serve

        url = serve().url
        _demo_servers.add(url)
        return url
    return os.environ.get("SEMITA_SERVER") or kept


def server_name(server):
    """What to call `server` on screen. The demo's port changes with each
    start."""
    return DEMO_NAME if server in _demo_servers else address.host(server)


def schedule_address(server):
    """Where the schedule of the event at `server` is, or None. The
    invented venue has an invented one; SEMITA_SCHEDULE names another."""
    if server in _demo_servers:
        return f"{server}/schedule.json"
    return os.environ.get("SEMITA_SCHEDULE") or sources.schedule_address(server)


def now(zone):
    """The time in `zone`. SEMITA_NOW=14:20 plays that time of today, so
    that a screenshot of the schedule looks the same at any hour."""
    moment = datetime.now(zone)
    if played := os.environ.get("SEMITA_NOW"):
        hour, _, minute = played.partition(":")
        moment = moment.replace(hour=int(hour), minute=int(minute or 0), second=0, microsecond=0)
    return moment


def is_played(server):
    """Whether the position and the server are both invented, so that there
    is nothing to agree to. Never true for a server chosen by the user."""
    return server in _demo_servers and bool(os.environ.get("SEMITA_POSITION"))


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
