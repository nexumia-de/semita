"""The invented venue of demo_venue.py as a c3nav server on localhost, for
trying the app without network and for the release screenshots."""

import json
import math
import re

from tests import demo_schedule
from tests import demo_venue as demo
from tests.floor_plan import tile_png
from tests.local_server import LocalServer
from tests.recorded_server import POINT, TILE, recorded


class _Answers(dict):
    """Also answers for every tile and every point on the map."""

    def get(self, line, default=None):
        if tile := TILE.fullmatch(line):
            return 200, tile_png(*map(int, tile.groups())), {}
        if point := POINT.fullmatch(line):
            return 200, _point(point[1]), {}
        return super().get(line, default)


def serve():
    """A running LocalServer; stop() ends it."""
    server = LocalServer()
    server.answers = _Answers()
    places = [_level(number, title) for number, title in demo.LEVELS.items()]
    places += [_group(*group) for group in demo.GROUPS] + [_place(room) for room in demo.ROOMS]
    for path, answer in {
        "map/bounds/": {"bounds": _corners(demo.BOUNDS)},
        "map/settings/": {
            "initial_bounds": _corners(demo.START),
            "initial_level": demo.GROUND,
            "tile_server": None,
        },
        "mapdata/levels/": [_level(number, title) for number, title in demo.LEVELS.items()],
        "map/locations/": places,
        "map/locations/?searchable=true": places,
        "routing/options/": recorded("route_options"),
        "updates/fetch/": recorded("updates_fetch"),
    }.items():
        server.api(path, answer)
    for room in demo.ROOMS:
        server.api(f"map/locations/{room.id}/display/", _details(room))
        server.api(f"map/locations/{room.id}/geometry/", _shape(room))
    server.answers["POST /api/v2/routing/route/"] = _route
    # Of today, whenever it is asked for.
    server.answers["GET /schedule.json"] = lambda _request: (200, demo_schedule.build(), {})
    return server


def _corners(box):
    return [list(box[:2]), list(box[2:])]


def _level(number, title):
    return {
        "locationtype": "level",
        "id": number,
        "effective_slug": f"level-{title}",
        "title": f"Level {title}",
        "subtitle": "Level",
        "effective_icon": "layers",
        "short_label": title,
        "level_index": title,
        "on_top_of": None,
        "base_altitude": 5.0 * int(title),
    }


def _group(number, slug, title, icon, words, members):
    count = f"{len(members)} locations" if len(members) > 1 else "1 location"
    return {
        "locationtype": "locationgroup",
        "id": number,
        "effective_slug": slug,
        "title": title,
        "subtitle": f"Location Group, {count}",
        "effective_icon": icon,
        "add_search": words,
        "locations": list(members),
    }


def _level_title(room):
    return f"Level {demo.LEVELS[room.level]}"


def _middle(box):
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def _place(room):
    shown = {"min_zoom": 1.9, "max_zoom": 10, "font_size": 16}
    if not room.small:
        shown = {"min_zoom": -10, "max_zoom": 10, "font_size": 22}
    return {
        "locationtype": "area" if room.kind == "area" else "space",
        "id": room.id,
        "effective_slug": room.slug,
        "title": room.title,
        "subtitle": _level_title(room),
        "effective_icon": room.icon,
        "add_search": room.words,
        "effective_label_settings": shown if room.label else None,
        "label_override": room.label,
        "point": [room.level, *_middle(room.box)],
        "bounds": _corners(room.box),
    }


def _shape(room):
    left, bottom, right, top = room.box
    ring = [[left, bottom], [right, bottom], [right, top], [left, top], [left, bottom]]
    return {
        "id": room.id,
        "level": room.level,
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }


def _details(room):
    level = _level(room.level, demo.LEVELS[room.level])
    groups = [
        {"id": number, "slug": slug, "title": title}
        for number, slug, title, *_, members in demo.GROUPS
        if room.id in members
    ]
    rows = [
        ["Level", {"id": level["id"], "slug": level["effective_slug"], "title": level["title"]}],
        ["Location Groups", groups],
    ]
    return _shape(room) | {"external_url": None, "display": rows}


def _point(point_id):
    """What the server says about "c:<level>:<x>:<y>"."""
    _c, index, x, y = re.split(":", point_id)
    x, y = float(x), float(y)
    level = next(number for number, title in demo.LEVELS.items() if title == index)
    around = [
        room
        for room in demo.ROOMS
        if room.level == level
        and room.box[0] <= x <= room.box[2]
        and room.box[1] <= y <= room.box[3]
    ]
    room = next((room for room in around if room.kind != "area"), None)
    return {
        "locationtype": "customlocation",
        "id": point_id,
        "effective_slug": point_id,
        "effective_icon": "pin_drop",
        "title": f"In {room.title}" if room else "In the Foyer",
        "subtitle": f"Level {index}",
        "level": level,
        "space": room.id if room else None,
        "areas": [found.id for found in around if found.kind == "area"],
        "nearby": [],
        "point": [level, x, y],
        "bounds": [[math.floor(x), math.floor(y)], [math.ceil(x), math.ceil(y)]],
    }


def _route(request):
    ends = json.loads(request[2])
    by_id = {room.id: room for room in demo.ROOMS}
    if (ends["origin"], ends["destination"]) != (21, 30):
        return 200, recorded("route_unreachable"), {}
    items = []
    length = 0
    for number, (x, y, level, waytype, texts) in enumerate(demo.ROUTE):
        if number:
            length += math.dist((x, y), demo.ROUTE[number - 1][:2])
        items.append(
            {
                "id": number,
                "coordinates": [x, y, 0.0],
                "waytype": waytype and {"id": waytype},
                "space": None,
                "level": level and {"id": level, "on_top_of": None},
                "descriptions": [list(text) for text in texts],
            }
        )
    metres, seconds = f"{length:.0f} m", length / 1.2
    minutes = f"{seconds // 60:.0f} min {seconds % 60:.0f} s"
    answer = recorded("route_3_274")
    return (
        200,
        {
            "options": answer["options"],
            "options_form": answer["options_form"],
            "result": {
                "origin": _place(by_id[21]),
                "destination": _place(by_id[30]),
                "distance": length,
                "duration": seconds,
                "distance_str": metres,
                "duration_str": minutes,
                "summary": f"{minutes} ({metres})",
                "options_summary": "",
                "items": items,
            },
        },
        {},
    )
