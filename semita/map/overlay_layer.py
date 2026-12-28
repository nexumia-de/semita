"""Draws route, outline, markers and position in the app's accent."""

import math
from dataclasses import replace

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Graphene, Gsk  # noqa: E402

from semita.map import overlays  # noqa: E402
from semita.map.drawing import circle, faded, path, stroke  # noqa: E402

ROUTE_WIDTH, ROUTE_BORDER = 5, 2
DASH = [1, 9]
# Pixels around the view that still belong to a drawn line.
MARGIN = 40
# A pin's head and how far its middle is above the place it points to.
PIN_RADIUS, PIN_HEIGHT = 12, 26
DOT_RADIUS = 9


class OverlayLayer:
    """What is shown now; the map view redraws after each change."""

    def __init__(self):
        self.markers = ()
        self.outline = None
        self.position = None
        self.route = ()
        self._smooth = {}

    def set_route(self, lines):
        self.route = tuple(replace(line, points=tuple(map(tuple, line.points))) for line in lines)
        self._smooth = {line: overlays.smooth(line.points) for line in self.route}

    def link_at(self, view, level, x, y, reach):
        """The level a route leads to near this place, or None."""
        found = [
            (overlays.distance(points, x, y), line.link)
            for line, points in self._smooth.items()
            if line.level == level and line.link is not None
        ]
        near, link = min(found, default=(math.inf, None))
        return link if near * view.scale <= reach else None

    def marker_boxes(self, level):
        """The room markers need, for label_choice.choose()."""
        size, top = PIN_RADIUS, PIN_HEIGHT + PIN_RADIUS
        return [
            (m.x, m.y, -size, -size, size, size)
            if m.kind == overlays.ORIGIN
            else (m.x, m.y, -size, -top, size, 0)
            for m in self.markers
            if m.level == level
        ]

    def draw_below_labels(self, snapshot, view, level, palette):
        if self.outline and self.outline.level == level:
            self._outline(snapshot, view, palette)
        if self.position and self.position.level == level:
            self._accuracy(snapshot, view, palette)
        for line in self.route:
            if line.level == level:
                self._route_line(snapshot, view, line, palette)

    def draw_above_labels(self, snapshot, view, level, palette):
        if self.position and self.position.level == level:
            x, y = view.to_widget(self.position.x, self.position.y)
            _disc(snapshot, x, y, DOT_RADIUS, palette)
        for marker in self.markers:
            if marker.level != level:
                continue
            x, y = view.to_widget(marker.x, marker.y)
            if not (-MARGIN < x < view.width + MARGIN and -MARGIN < y < view.height + MARGIN):
                continue
            if marker.kind == overlays.ORIGIN:
                _ring(snapshot, x, y, palette)
            else:
                _pin(snapshot, x, y, marker.kind == overlays.DESTINATION, palette)

    def _outline(self, snapshot, view, palette):
        area = _area(view)
        rings = [ring for ring in self.outline.rings if _touches(ring, area)]
        if rings:
            shape = path(view, rings, closed=True)
            snapshot.append_fill(shape, Gsk.FillRule.EVEN_ODD, faded(palette.accent, 0.25))
        lines = [
            part for line in (*rings, *self.outline.lines) for _, part in overlays.clip(line, area)
        ]
        if lines:
            snapshot.append_stroke(path(view, lines), stroke(3), palette.accent)
        for point in self.outline.points:
            _disc(snapshot, *view.to_widget(*point), DOT_RADIUS, palette)

    def _accuracy(self, snapshot, view, palette):
        radius = self.position.accuracy * view.scale
        # A circle around the whole view would only tint it.
        if DOT_RADIUS < radius < math.hypot(view.width, view.height):
            shape = circle(*view.to_widget(self.position.x, self.position.y), radius)
            snapshot.append_fill(shape, Gsk.FillRule.WINDING, faded(palette.accent, 0.15))
            snapshot.append_stroke(shape, stroke(1), faded(palette.accent, 0.5))

    def _route_line(self, snapshot, view, line, palette):
        parts = overlays.clip(self._smooth[line], _area(view))
        if not parts:
            return
        border = stroke(ROUTE_WIDTH + 2 * ROUTE_BORDER)
        snapshot.append_stroke(path(view, [p for _, p in parts]), border, palette.on_accent)
        dashed = line.dashed or line.link is not None
        for before, points in parts:
            # The dashes stay in place while the start is out of view.
            pen = stroke(ROUTE_WIDTH, DASH if dashed else None, before * view.scale % sum(DASH))
            snapshot.append_stroke(path(view, [points]), pen, palette.accent)


def _area(view):
    left, bottom, right, top = view.area
    margin = MARGIN / view.scale
    return left - margin, bottom - margin, right + margin, top + margin


def _touches(points, area):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs) <= area[2] and max(xs) >= area[0] and min(ys) <= area[3] and max(ys) >= area[1]


def _disc(snapshot, x, y, radius, palette):
    fill = Gsk.FillRule.WINDING
    snapshot.append_fill(circle(x, y, radius), fill, palette.on_accent)
    snapshot.append_fill(circle(x, y, radius - 3), fill, palette.accent)


def _ring(snapshot, x, y, palette):
    """Where a route starts."""
    fill = Gsk.FillRule.WINDING
    snapshot.append_fill(circle(x, y, 11), fill, palette.on_accent)
    snapshot.append_fill(circle(x, y, 9), fill, palette.accent)
    snapshot.append_fill(circle(x, y, 4), fill, palette.on_accent)


def _pin(snapshot, x, y, goal, palette):
    """A drop whose tip is on the place; the goal of a route is filled."""
    builder = Gsk.PathBuilder()
    middle, radius = y - PIN_HEIGHT, PIN_RADIUS
    # Tangents from the tip to the head.
    angle = math.asin(radius / PIN_HEIGHT)
    side, height = radius * math.cos(angle), radius * math.sin(angle)
    builder.move_to(x, y)
    builder.line_to(x + side, middle + height)
    builder.svg_arc_to(radius, radius, 0, True, False, x - side, middle + height)
    builder.close()
    shape = builder.to_path()
    snapshot.append_stroke(shape, stroke(4), palette.on_accent)
    snapshot.append_fill(shape, Gsk.FillRule.WINDING, palette.accent)
    if goal:
        square = Graphene.Rect().init(x - 4, middle - 4, 8, 8)
        snapshot.append_color(palette.on_accent, square)
    else:
        snapshot.append_fill(circle(x, middle, 5), Gsk.FillRule.WINDING, palette.on_accent)
