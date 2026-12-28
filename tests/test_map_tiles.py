"""Tile numbering against docs/tiles.md, i.e. against the server's source."""

import pytest

from semita.map import tiles
from semita.map.tiles import Tile

BOUNDS = (-164.05, -44.02, 836.95, 555.98)


def server_bounds(tile):
    """get_tile_bounds() of c3nav's mapdata/utils/tiles.py, without the
    pixel of overlap."""
    size = 256 / 2**tile.zoom
    left, bottom = size * tile.x, size * (-tile.y - 1)
    return left, bottom, left + size, bottom + size


def test_the_example_of_the_docs():
    tile = tiles.tile_at(2, 0, 430, 270)
    assert tile == Tile(2, 0, 1, -2)
    assert tile.bounds() == (256, 256, 512, 512)


@pytest.mark.parametrize("zoom", range(-2, 6))
@pytest.mark.parametrize("point", [(430, 270), (-100, -40), (0, 0), (511.9, 0.1)])
def test_a_tile_contains_its_point_and_agrees_with_the_server(zoom, point):
    tile = tiles.tile_at(2, zoom, *point)
    left, bottom, right, top = tile.bounds()
    assert (left, bottom, right, top) == server_bounds(tile)
    assert left <= point[0] < right
    assert bottom < point[1] <= top


def test_size_of_a_tile():
    assert [tiles.metres(zoom) for zoom in (-2, 0, 5)] == [1024, 256, 8]


@pytest.mark.parametrize("zoom", range(-1, 6))
def test_parents_and_children_agree(zoom):
    tile = tiles.tile_at(2, zoom, -100, 270)
    assert tile in tile.parent().children()
    assert tile.parent() == tiles.tile_at(2, zoom - 1, -100, 270)


def test_no_tile_beyond_the_zoom_range():
    assert Tile(2, -2, 0, -1).parent() is None
    assert Tile(2, 5, 0, -1).children() == []


def test_covering_stays_inside_the_map():
    everything = tiles.covering(2, 0, (-5000, -5000, 5000, 5000), BOUNDS)
    assert {tile.x for tile in everything} == {-1, 0, 1, 2, 3}
    assert {tile.y for tile in everything} == {-3, -2, -1, 0}
    assert tiles.covering(2, 0, (900, 0, 1000, 100), BOUNDS) == []


def test_covering_is_exact_at_tile_edges_and_starts_in_the_middle():
    assert tiles.covering(2, 0, (256, 256, 512, 512), BOUNDS) == [Tile(2, 0, 1, -2)]
    found = tiles.covering(2, 1, (0, 0, 640, 512), BOUNDS)
    assert len(found) == 20
    assert found[0].x == 2
    assert found[0].y in (-2, -3)


@pytest.mark.parametrize(
    ("zoom", "scale", "expected"),
    [(0, 1, 0), (0.4, 1, 0), (0.6, 1, 1), (0, 2, 1), (0, 3, 1), (6, 3, 5), (-2, 1, -2)],
)
def test_tile_zoom_for_a_screen(zoom, scale, expected):
    assert tiles.zoom_for(zoom, scale) == expected


def test_picture_overlaps_its_neighbour_by_one_pixel():
    assert tiles.image_ratio(257) == 257 / 256
    assert tiles.image_ratio(256) == 1


def test_url():
    expected = "https://tiles.example/2/-1/0/-2/0.png"
    assert tiles.tile_url("https://tiles.example/", Tile(2, -1, 0, -2)) == expected
    assert tiles.tile_url("https://tiles.example", Tile(2, -1, 0, -2)) == expected
    assert tiles.tile_url("https://a.example/map/", Tile(2, 0, 0, 0), -1).endswith(
        "/map/2/0/0/0/-1.png"
    )
