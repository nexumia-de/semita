"""The recorded answers and synthetic tiles as a c3nav server on localhost,
for the UI tests and for screenshots (SEMITA_DEMO)."""

import json
import re
from pathlib import Path

from tests.local_server import LocalServer
from tests.synthetic_tiles import tile_png

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "40c3"
TILE = re.compile(r"GET /map/(\d+)/(-?\d+)/(-?\d+)/(-?\d+)/0\.png")
POINT = re.compile(r"GET /api/v2/map/locations/(c:[^/]+)/")


def recorded(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


class _Answers(dict):
    """Also answers for every tile and every point on the map."""

    def get(self, line, default=None):
        if tile := TILE.fullmatch(line):
            return 200, tile_png(*map(int, tile.groups())), {}
        if point := POINT.fullmatch(line):
            name = {"id": point[1], "slug": point[1], "effective_slug": point[1]}
            return 200, recorded("location_custom") | name, {}
        return super().get(line, default)


def _route(request):
    ends = json.loads(request[2])
    name = f"route_{ends['origin']}_{ends['destination']}"
    known = (FIXTURES / f"{name}.json").exists()
    return 200, recorded(name if known else "route_unreachable"), {}


def serve():
    """A running LocalServer; stop() ends it."""
    server = LocalServer()
    server.answers = _Answers()
    for path, name in {
        "map/bounds/": "bounds",
        "mapdata/levels/": "levels",
        "map/locations/": "locations",
        "map/locations/?searchable=true": "locations_searchable",
        "map/locations/274/display/": "location_display_274",
        "map/locations/274/geometry/": "location_geometry_274",
        "routing/options/": "route_options",
        "updates/fetch/": "updates_fetch",
    }.items():
        server.api(path, recorded(name))
    # The tiles come from this server too.
    server.api("map/settings/", recorded("settings") | {"tile_server": None})
    server.answers["POST /api/v2/routing/route/"] = _route
    return server
