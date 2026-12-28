import math

import pytest

from semita.map import label_choice, overlays
from semita.map.overlays import Label, Outline


def test_outline_from_recorded_geometry(recorded):
    place = recorded("location_geometry_274")
    outline = Outline.from_geojson(place["level"], place["geometry"])
    assert outline.level == 2
    assert outline.rings[0][0] == (236.26, 340.9)


def test_outline_of_every_kind():
    ring = [[0, 0], [1, 0], [1, 1], [0, 0]]
    outline = Outline.from_geojson(
        2,
        {
            "type": "GeometryCollection",
            "geometries": [
                {"type": "MultiPolygon", "coordinates": [[ring], [ring, ring]]},
                {"type": "LineString", "coordinates": [[0, 0], [5, 5]]},
                {"type": "MultiPoint", "coordinates": [[3, 4]]},
            ],
        },
    )
    assert (len(outline.rings), len(outline.lines), outline.points) == (3, 1, ((3, 4),))


def test_smooth_keeps_the_ends():
    points = [(0, 0), (10, 0), (10, 10)]
    smooth = overlays.smooth(points)
    assert (smooth[0], smooth[-1]) == ((0, 0), (10, 10))
    assert (10, 0) not in smooth
    assert overlays.smooth(points[:2]) == points[:2]


def test_clip_keeps_the_visible_parts_and_their_place_on_the_line():
    area = (0, 0, 10, 10)
    # In, out over the right edge, and back in at the top.
    parts = overlays.clip([(5, 5), (15, 5), (15, 20), (5, 20), (5, 8)], area)
    assert [part for _, part in parts] == [[(5, 5), (10, 5)], [(5, 10), (5, 8)]]
    assert parts[1][0] == pytest.approx(10 + 15 + 10 + 10)
    assert overlays.clip([(20, 20), (30, 30)], area) == []
    inside = [(1, 1), (2, 2), (3, 1)]
    assert overlays.clip(inside, area) == [(0, inside)]


def test_distance_to_a_line():
    assert overlays.distance([(0, 0), (10, 0)], 5, 3) == 3
    assert overlays.distance([(0, 0), (10, 0)], 13, 4) == 5
    assert overlays.distance([], 1, 1) == math.inf


def choose(labels, zoom, taken=()):
    ordered = label_choice.in_order(labels)
    chosen = label_choice.choose(ordered, zoom, lambda _label: (60, 20), taken)
    return [label.text for label in chosen]


def test_labels_appear_with_their_zoom():
    labels = [Label(2, 0, 0, "hall"), Label(2, 100, 0, "room", min_zoom=2)]
    assert choose(labels, 1.9) == ["hall"]
    assert choose(labels, 2) == ["hall", "room"]


def test_labels_do_not_overlap():
    labels = [Label(2, 0, 0, "small", 12), Label(2, 10, 0, "large", 24)]
    assert choose(labels, 0) == ["large"]
    assert choose(labels, 4) == ["large", "small"]


def test_a_label_past_its_zoom_gives_way():
    labels = [Label(2, 0, 0, "hall", 24, max_zoom=1), Label(2, 5, 0, "room", min_zoom=1)]
    assert choose(labels, 0) == ["hall"]
    assert choose(labels, 2) == ["room"]
    assert choose(labels, 5) == ["room", "hall"]


def test_a_marker_needs_its_room():
    labels = [Label(2, 0, 10, "above")]
    assert choose(labels, 0, [(0, 0, -12, -38, 12, 0)]) == []
    assert choose(labels, 3, [(0, 0, -12, -38, 12, 0)]) == ["above"]
