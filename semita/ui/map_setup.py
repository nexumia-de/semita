"""Builds the map view for a venue and carries its view over."""

from semita.development import tile_fetch
from semita.map import Level, MapView


def make_map(client, venue, view):
    """`view` is (level, x, y, zoom) to start with, or None for the
    server's."""
    start = venue.settings.initial_bounds
    map_view = MapView(
        tile_base=client.tile_base(venue.settings),
        fetch=tile_fetch(client),
        bounds=box(venue.bounds),
        initial_bounds=box(start) if start else None,
        initial_level=venue.settings.initial_level,
        levels=[
            Level(level.id, level.short_label, level.title, level.altitude)
            for level in venue.main_levels
        ],
    )
    map_view.set_labels(venue.labels())
    if view is not None:
        level, x, y, zoom = view
        map_view.centre_on(x, y, level, zoom)
    return map_view


def current_view(map_view):
    """What make_map() takes; None before the map had a size."""
    view = map_view.view
    return (map_view.level, view.x, view.y, view.zoom) if view.width else None


def same_map(old, new):
    """Whether the map view of `old` fits `new`: only names can differ."""
    parts = ("server", "settings", "bounds", "levels")
    return old is not None and all(getattr(old, p) == getattr(new, p) for p in parts)


def box(bounds):
    return bounds.left, bounds.bottom, bounds.right, bounds.top
