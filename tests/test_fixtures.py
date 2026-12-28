"""The facts of docs/c3nav-api.md and docs/tiles.md the app builds on,
checked against the recorded answers."""

import pytest

from tests.synthetic_tiles import tile_png


def test_main_levels(recorded):
    main = [level for level in recorded("levels") if level["on_top_of"] is None]
    assert [level["short_label"] for level in main] == ["0", "Z", "1", "2", "3"]


def test_points_name_their_level_first(recorded):
    levels = {level["id"] for level in recorded("levels")}
    points = [item["point"] for item in recorded("locations") if item.get("point")]
    assert points
    assert all(point[0] in levels and len(point) == 3 for point in points)


@pytest.mark.parametrize("name", ["route_3_274", "route_3_476"])
def test_a_route_starts_with_a_level(recorded, name):
    items = recorded(name)["result"]["items"]
    assert items[0]["level"]["on_top_of"] is None
    assert items[-1]["descriptions"][-1][0] == "done"


def test_no_route_has_an_error_and_no_result(recorded):
    answer = recorded("route_unreachable")
    assert answer["error"]
    assert "result" not in answer


def test_synthetic_tile_is_a_texture():
    import gi

    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk, GLib

    texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(tile_png(2, 0, 1, -2)))
    assert (texture.get_width(), texture.get_height()) == (257, 257)
