"""What the app can show on top of the tiles, as plain data in metres."""

import math
from dataclasses import dataclass

# Marker kinds.
PLACE, ORIGIN, DESTINATION = "place", "origin", "destination"


@dataclass(frozen=True)
class Marker:
    level: int
    x: float
    y: float
    kind: str = PLACE


@dataclass(frozen=True)
class Spot:
    """One of many places shown at once, such as every toilet. `icon` is
    the name of a symbolic icon, or None for a plain dot."""

    level: int
    x: float
    y: float
    icon: str | None = None


@dataclass(frozen=True)
class Outline:
    """A highlighted place: closed rings, open lines and single points,
    each a list of (x, y)."""

    level: int
    rings: tuple = ()
    lines: tuple = ()
    points: tuple = ()

    @classmethod
    def from_geojson(cls, level, geometry):
        rings, lines, points = [], [], []
        _collect(geometry, rings, lines, points)
        return cls(level, tuple(rings), tuple(lines), tuple(points))


@dataclass(frozen=True)
class RouteLine:
    """One part of a route on one level. `dashed` for a way that is only
    indicated; with `link` a tap on the line opens that level."""

    level: int
    points: tuple
    dashed: bool = False
    link: int | None = None


@dataclass(frozen=True)
class Position:
    """The user's own place; `accuracy` is a radius in metres."""

    level: int
    x: float
    y: float
    accuracy: float = 0


@dataclass(frozen=True)
class Label:
    """A name on the map, shown from `min_zoom` on. From `max_zoom` on it
    only gets the room others leave."""

    level: int
    x: float
    y: float
    text: str
    font_size: float = 16
    min_zoom: float | None = None
    max_zoom: float | None = None


def _collect(geometry, rings, lines, points):
    kind = geometry["type"]
    if kind == "GeometryCollection":
        for part in geometry["geometries"]:
            _collect(part, rings, lines, points)
        return
    coordinates = geometry["coordinates"]
    if kind.startswith("Multi"):
        for part in coordinates:
            _collect({"type": kind[5:], "coordinates": part}, rings, lines, points)
    elif kind == "Polygon":
        rings.extend(tuple((p[0], p[1]) for p in ring) for ring in coordinates)
    elif kind == "LineString":
        lines.append(tuple((p[0], p[1]) for p in coordinates))
    elif kind == "Point":
        points.append((coordinates[0], coordinates[1]))


def smooth(points, rounds=4):
    """Rounded corners (Chaikin), as the web client draws routes."""
    points = [(p[0], p[1]) for p in points]
    for _ in range(rounds if len(points) > 2 else 0):
        cut = [points[0]]
        for before, point, after in zip(points, points[1:], points[2:], strict=False):
            cut.append(_mix(point, before))
            cut.append(_mix(point, after))
        points = [*cut, points[-1]]
    return points


def _mix(point, other):
    return (point[0] * 5 + other[0]) / 6, (point[1] * 5 + other[1]) / 6


def clip(points, area):
    """The parts of a line inside `area` (left, bottom, right, top):
    [(length of the line before the part, points)]. A route is hundreds of
    metres long; only the visible part may become a path to draw."""
    parts, current, walked = [], None, 0.0
    for start, end in zip(points, points[1:], strict=False):
        length = math.dist(start, end)
        inside = _clip_segment(start, end, area)
        if inside:
            t0, t1 = inside
            if current is None or t0 > 0:
                current = [_along(start, end, t0)]
                parts.append((walked + t0 * length, current))
            current.append(_along(start, end, t1))
            if t1 < 1:
                current = None
        else:
            current = None
        walked += length
    return parts


def _along(start, end, t):
    return start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t


def _clip_segment(start, end, area):
    """Liang-Barsky: the visible (t0, t1) of the segment, or None."""
    t0, t1 = 0.0, 1.0
    for axis in (0, 1):
        delta = end[axis] - start[axis]
        low, high = area[axis] - start[axis], area[axis + 2] - start[axis]
        if delta == 0:
            if low > 0 or high < 0:
                return None
            continue
        near, far = sorted((low / delta, high / delta))
        t0, t1 = max(t0, near), min(t1, far)
        if t0 > t1:
            return None
    return t0, t1


def distance(points, x, y):
    """From a point to the nearest place of a line."""
    best = math.inf
    for start, end in zip(points, points[1:], strict=False):
        dx, dy = end[0] - start[0], end[1] - start[1]
        square = dx * dx + dy * dy
        t = ((x - start[0]) * dx + (y - start[1]) * dy) / square if square else 0
        best = min(best, math.dist((x, y), _along(start, end, min(1, max(0, t)))))
    return best
