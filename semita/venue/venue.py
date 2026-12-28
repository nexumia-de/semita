"""The levels and places of one server, and what the map shows of them."""

import math
from dataclasses import replace
from functools import cached_property

from semita.api import models
from semita.map import overlays

# Metres a tap may miss a place by, however far the map is zoomed out.
NEAR = 8
# Types that are an area on the map, not a single point.
AREAS = ("space", "area")
MOVING = "dynamiclocation"
POINT = "customlocation"


class Venue:
    """Read-only. `places` are all of the server's locations, `index` the
    SearchIndex; both are empty until they have arrived."""

    def __init__(self, server, settings, bounds, levels, places=(), index=None):
        self.server = server
        self.settings = settings
        self.bounds = bounds
        self.levels = tuple(levels)
        self.places = tuple(places)
        self.index = index
        self._levels = {level.id: level for level in self.levels}

    @cached_property
    def by_id(self):
        return {place.id: place for place in self.places}

    def find(self, name):
        """The place with this slug or id (as text), or None."""
        return next((p for p in self.places if name in (p.slug, str(p.id))), None)

    @property
    def main_levels(self):
        """Those with a button, from the lowest to the highest."""
        return [level for level in self.levels if level.on_top_of is None]

    @property
    def categories(self):
        """The groups that have places, the most important first."""
        ordered = self.index.places if self.index else self.places
        return [p for p in ordered if p.type == "locationgroup" and p.members]

    def level(self, level_id):
        return self._levels.get(level_id)

    def main_level(self, level_id):
        """The level that shows what is on `level_id`: itself, or the one a
        landing lies on."""
        level = self._levels.get(level_id)
        return level_id if level is None or level.on_top_of is None else level.on_top_of

    def labels(self):
        """The names on the map."""
        return [
            overlays.Label(
                self.main_level(place.point.level),
                place.point.x,
                place.point.y,
                place.label,
                place.label_settings.font_size,
                place.label_settings.min_zoom,
                place.label_settings.max_zoom,
            )
            for place in self.places
            if place.point and place.label_settings
        ]

    def members(self, place):
        """The places of a group that the app knows."""
        return [self.by_id[member] for member in place.members if member in self.by_id]

    def points(self, place):
        """Where `place` is, as Points on main levels: one per member of a
        group, none for a level or a moving place without a position."""
        places = self.members(place) if place.members else [place]
        return [
            replace(point, level=self.main_level(point.level))
            for point in (known.point for known in places)
            if point is not None
        ]

    def markers(self, place):
        return [overlays.Marker(point.level, point.x, point.y) for point in self.points(place)]

    def area(self, place, level):
        """(level, (left, bottom, right, top)) to show `place`; a group on
        `level` if it is there, else on the level with most of it. None if
        the place is nowhere."""
        points = self.points(place)
        if not points:
            return None
        if place.bounds and not place.members:
            box = place.bounds
            return points[0].level, (box.left, box.bottom, box.right, box.top)
        return self.extent(points, level)

    @staticmethod
    def extent(points, level):
        """(level, (left, bottom, right, top)) around the Points of one
        level: of `level` if some are there, else of the one with most.
        None without points."""
        found = [point.level for point in points]
        if not found:
            return None
        if level not in found:
            level = max(found, key=found.count)
        here = [point for point in points if point.level == level]
        xs, ys = [point.x for point in here], [point.y for point in here]
        return level, (min(xs), min(ys), max(xs), max(ys))

    def nearest(self, level, x, y, zoom, reach):
        """The point of interest or named place whose point is within `reach`
        metres of a tap, or None. Names the map does not show at `zoom` do
        not count: the user cannot have meant them."""
        best, distance = None, min(reach, NEAR)
        for place in self.places:
            point = place.point
            if point is None or self.main_level(point.level) != level:
                continue
            shown = place.label_settings
            if place.type != "poi" and (shown is None or shown.min_zoom > zoom):
                continue
            away = math.hypot(point.x - x, point.y - y)
            if away <= distance:
                best, distance = place, away
        return best

    def around(self, level, x, y):
        """Without the server: the smallest place whose box holds the point,
        or None. Boxes are larger than places that lie askew."""
        found = [
            place
            for place in self.places
            if place.type in AREAS
            and place.point
            and place.bounds
            and self.main_level(place.point.level) == level
            and place.bounds.left <= x <= place.bounds.right
            and place.bounds.bottom <= y <= place.bounds.top
        ]
        return min(found, key=self.size, default=None)

    def containing(self, point):
        """The place that a point on the map (a customlocation from the
        server) lies in: the smallest of its areas, else its space."""
        areas = [self.by_id[area] for area in point.areas if area in self.by_id]
        if areas:
            return min(areas, key=self.size)
        return self.by_id.get(point.space)

    def custom_id(self, level, x, y):
        """The server's id of a point on a level, None on an unknown one."""
        found = self.level(level)
        return None if found is None else models.custom_id(found, x, y)

    def bare_point(self, level, x, y):
        """A Location for a point on the map when the server cannot describe
        it."""
        point_id = self.custom_id(level, x, y)
        data = {
            "id": point_id,
            "locationtype": POINT,
            "effective_slug": point_id,
            "title": "Point on the Map",
            "subtitle": self.level(level).title,
            "effective_icon": "pin_drop",
            "point": [level, x, y],
            "level": level,
        }
        return models.Location.parse(data)

    def link(self, place):
        """The web page that shows `place`."""
        return f"{self.server}/l/{place.slug}/"

    def route_link(self, origin, destination):
        return f"{self.server}/r/{origin.slug}/{destination.slug}/"

    @staticmethod
    def size(place):
        """Square metres of the box around `place`."""
        box = place.bounds
        return (box.right - box.left) * (box.top - box.bottom) if box else math.inf
