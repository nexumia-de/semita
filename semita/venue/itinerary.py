"""A route as the app shows it: lines per level and steps to read
(docs/routing.md). The split follows _display_route_result in c3nav.js."""

import math
from dataclasses import dataclass

from semita.map.overlays import DESTINATION, ORIGIN, Marker, RouteLine

# Places that are an area: the route ends at their edge, not at their point.
_WITH_EXTENT = ("level", "space", "area")


@dataclass(frozen=True)
class Step:
    """One instruction. `level` is the main level that shows it, `points`
    the way it describes, at least one (x, y)."""

    icon: str
    text: str
    level: int
    points: tuple
    distance: float

    @property
    def bounds(self):
        return _bounds(self.points)


class Itinerary:
    def __init__(self, route, venue):
        self.route = route
        self.lines = tuple(_lines(route, venue))
        self.steps = tuple(_steps(route.items, venue))
        self.markers = tuple(_markers(route, venue))

    @property
    def start(self):
        """(level, bounds) of the part on the first level, or None."""
        if not self.lines:
            return None
        level = self.markers[0].level if self.markers else self.lines[0].level
        points = [p for line in self.lines if line.level == level for p in line.points]
        return (level, _bounds(points)) if points else None


def distance_text(metres):
    """ "85 m", rounded to 5 m from 20 m on: nobody measures while walking."""
    if metres >= 1000:
        return f"{metres / 1000:.1f} km"
    return f"{5 * round(metres / 5) if metres >= 20 else max(1, round(metres))} m"


def _lines(route, venue):
    items = route.items
    if not items:
        yield from _direct(route, venue)
        return
    drawn = []
    first = last = None  # main levels
    collected, link = [], []
    between = True  # on an intermediate level
    for item in items:
        collected.append((item.x, item.y))
        if not item.enters_level:
            continue
        if between:
            link += collected
        elif item.on_top_of is None:
            drawn.append(RouteLine(last, tuple(collected[:-1])))
        else:
            drawn.append(RouteLine(last, tuple(collected)))
        if item.on_top_of is not None:
            between = True
        else:
            if last is not None:
                if not between:  # straight from main level to main level
                    link = collected[-2:]
                drawn.append(RouteLine(last, tuple(link), link=item.level))
                drawn.append(RouteLine(item.level, tuple(link), link=last))
            between = False
            first = item.level if first is None else first
            last = item.level
            link = []
        collected = collected[-1:]
    if last is None:  # only ever on an intermediate level
        first = last = venue.main_level(items[0].level)
    drawn += [RouteLine(last, tuple(link)), RouteLine(last, tuple(collected))]
    ends = (route.origin, items[0], first), (route.destination, items[-1], last)
    for place, item, level in ends:
        if place.point and place.type not in _WITH_EXTENT:
            points = ((place.point.x, place.point.y), (item.x, item.y))
            drawn.append(RouteLine(level, points, dashed=True))
    yield from (line for line in drawn if len(set(line.points)) > 1)


def _direct(route, venue):
    start, end = route.origin.point, route.destination.point
    if start and end and (start.x, start.y) != (end.x, end.y):
        points = ((start.x, start.y), (end.x, end.y))
        yield RouteLine(venue.main_level(start.level), points, dashed=True)


def _steps(items, venue):
    way = []  # since the last instruction
    for item in items:
        way.append(item)
        if not item.instructions:
            continue
        for icon, text in item.instructions:
            points = tuple((i.x, i.y) for i in way)
            yield Step(icon, text, venue.main_level(way[0].level), points, _length(way))
            # A second text at the same point is about being there.
            way = [item]


def _markers(route, venue):
    ends = ((route.origin, ORIGIN, 0), (route.destination, DESTINATION, -1))
    for place, kind, index in ends:
        point = place.point
        if route.items and (point is None or place.type in _WITH_EXTENT):
            point = route.items[index]
        if point is not None:
            yield Marker(venue.main_level(point.level), point.x, point.y, kind)


def _length(items):
    return sum(
        math.dist((a.x, a.y, a.altitude), (b.x, b.y, b.altitude))
        for a, b in zip(items, items[1:], strict=False)
    )


def _bounds(points):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)
