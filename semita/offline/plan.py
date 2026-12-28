"""Which tiles make a venue usable without network. No requests."""

from dataclasses import dataclass

from semita.map import tiles

# 8 pixels per metre: rooms can be told apart. The next one is four times
# as many tiles.
FINEST = 3
# No venue's download asks the server for more; a larger one gets coarser.
MOST = 1500
# Metres around the outermost places.
MARGIN = 10
# Bytes of a tile while none is known: a fully drawn preview image of the
# server has 0.34 bytes per pixel, many tiles are emptier.
TYPICAL = 20_000


@dataclass(frozen=True)
class Plan:
    """`tiles` from coarse to fine, so that a part of them is a whole map.
    Empty when even the coarsest zoom has too many."""

    tiles: tuple

    @classmethod
    def for_venue(cls, venue, most=MOST):
        box = venue.bounds
        bounds = box.left, box.bottom, box.right, box.top
        areas = _areas(venue, bounds)
        chosen = []
        for zoom in range(tiles.MIN_ZOOM, FINEST + 1):
            step = [
                tile
                for level, area in areas.items()
                for tile in tiles.covering(level, zoom, area, bounds)
            ]
            if len(chosen) + len(step) > most:
                break
            chosen += step
        return cls(tuple(chosen))

    @property
    def finest(self):
        return self.tiles[-1].zoom if self.tiles else None

    def size(self, stored=(0, 0)):
        """About how many bytes; `stored` are the number and the bytes of
        the tiles on disk, whose mean counts once there are enough."""
        count, size = stored
        each = size / count if count >= 20 else TYPICAL
        return round(len(self.tiles) * each)


def _areas(venue, bounds):
    """Per main level the box around its places: the map's bounds are far
    larger than the building. The whole level while no place is known."""
    boxes = {}
    for place in venue.places:
        if place.point and place.bounds and not place.members:
            level = venue.main_level(place.point.level)
            boxes.setdefault(level, []).append(place.bounds)
    if not boxes:
        return {level.id: bounds for level in venue.main_levels}
    return {
        level.id: (
            min(box.left for box in boxes[level.id]) - MARGIN,
            min(box.bottom for box in boxes[level.id]) - MARGIN,
            max(box.right for box in boxes[level.id]) + MARGIN,
            max(box.top for box in boxes[level.id]) + MARGIN,
        )
        for level in venue.main_levels
        if level.id in boxes
    }
