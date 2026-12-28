"""The app with a map of synthetic tiles and recorded places and route, to
look at the map widget without a tile server (docs/dev-environment.md):

    python -m tests.demo_map [LEVEL_ID]
"""

import json
import sys

from semita import main
from semita.map import (
    DESTINATION,
    ORIGIN,
    PLACE,
    Label,
    Level,
    MapView,
    Marker,
    Position,
    RouteLine,
    Spot,
)
from tests.conftest import FIXTURES
from tests.synthetic_tiles import tile_reply


def recorded(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def flat(bounds):
    return (*bounds[0], *bounds[1])


def map_view(**options):
    settings = recorded("settings")
    return MapView(
        tile_base="https://tiles.invalid/",
        fetch=options.pop("fetch", tile_reply),
        bounds=flat(recorded("bounds")["bounds"]),
        initial_bounds=flat(settings["initial_bounds"]),
        initial_level=settings["initial_level"],
        levels=[
            Level(level["id"], level["short_label"], level["title"], level["base_altitude"])
            for level in recorded("levels")
            if level["on_top_of"] is None
        ],
        **options,
    )


def labels():
    for place in recorded("locations"):
        if place.get("point") and (style := place.get("effective_label_settings")):
            level, x, y = place["point"]
            text = place["label_override"] or place["title"]
            yield Label(level, x, y, text, **style)


def fill(view):
    view.set_labels(labels())
    items = [item["coordinates"][:2] for item in recorded("route_3_476")["result"]["items"]]
    # Only to look at: the real split into levels is the route's job.
    view.set_route(
        [
            RouteLine(2, ((262.84, 230.82), tuple(items[0])), dashed=True),
            RouteLine(2, tuple(map(tuple, items[:30]))),
            RouteLine(2, tuple(map(tuple, items[29:])), link=215),
            RouteLine(215, tuple(map(tuple, items[29:]))),
        ]
    )
    # Not real places: one with an icon, one unknown to the theme, one plain.
    view.set_spots(
        [
            Spot(2, 390, 300, "semita-toilets-symbolic"),
            Spot(2, 410, 300, "no-such-icon"),
            Spot(215, 400, 310),
        ]
    )
    view.set_markers(
        [
            Marker(2, 262.84, 230.82, ORIGIN),
            Marker(215, 564.79, 285.01, DESTINATION),
            Marker(2, 512, 256, PLACE),  # a corner of the synthetic tiles
        ]
    )
    outline = recorded("location_geometry_274")
    view.set_highlight(outline["level"], outline["geometry"])
    view.set_position(Position(2, 330, 250, 12))


def run(level):
    app = main.Application()

    def show(_app):
        view = map_view()
        fill(view)
        if level:
            view.centre_on(564.79, 285.01, level, 1.4)
        app.props.active_window.show_map(view)

    app.connect_after("activate", show)
    return app.run([])


if __name__ == "__main__":
    sys.exit(run(int(sys.argv[1]) if sys.argv[1:] else None))
