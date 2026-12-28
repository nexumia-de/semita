import pytest

from semita.map.viewport import MAX_ZOOM, OVERHANG, Insets, Viewport

BOUNDS = (-164.05, -44.02, 836.95, 555.98)
VIEW = Viewport(430, 270, 1, 360, 720)


def near(*values):
    return pytest.approx(values)


def test_y_points_up():
    assert VIEW.to_widget(430, 270) == (180, 360)
    assert VIEW.to_widget(440, 280) == (200, 340)
    assert VIEW.to_map(200, 340) == (440, 280)
    assert VIEW.area == (340, 90, 520, 450)


def test_the_map_follows_the_finger():
    before = VIEW.to_map(100, 100)
    assert VIEW.panned(30, -20).to_map(130, 80) == near(*before)


def test_zoom_keeps_the_place_under_the_fingers():
    place = VIEW.to_map(50, 600)
    view = VIEW.zoomed(2.7, 50, 600)
    assert view.zoom == 2.7
    assert view.to_map(50, 600) == near(*place)


def test_insets_shift_the_middle():
    view = VIEW.centred(400, 250, 2, Insets(top=0, bottom=200))
    assert view.to_widget(400, 250) == near(180, 260)


@pytest.mark.parametrize("insets", [Insets(), Insets(top=60, right=70, bottom=200)])
def test_fit_shows_everything(insets):
    bounds = (98, 126, 765, 420)
    view = VIEW.fitting(bounds, insets)
    left, bottom = view.to_widget(bounds[0], bounds[1])
    right, top = view.to_widget(bounds[2], bounds[3])
    assert insets.left < left < right < 360 - insets.right
    assert insets.top < top < bottom < 720 - insets.bottom


def test_fit_of_a_point_has_a_limit():
    assert VIEW.fitting((5, 5, 5, 5), max_zoom=3).zoom == 3


def test_clamped_to_the_map():
    view = Viewport(5000, -5000, 9, 360, 720).clamped(BOUNDS)
    assert view.zoom == MAX_ZOOM
    right, bottom = view.to_widget(BOUNDS[2], BOUNDS[1])
    assert right == pytest.approx(360 * (1 - OVERHANG))
    assert bottom == pytest.approx(720 * (1 - OVERHANG))


def test_zoomed_out_shows_the_whole_map():
    view = Viewport(336, 256, -9, 360, 720).clamped(BOUNDS)
    assert view.area[0] < BOUNDS[0]
    assert view.area[2] > BOUNDS[2]
    # A huge window: the coarsest tiles are the limit.
    assert Viewport(0, 0, -9, 100, 100).clamped((0, 0, 99999, 99999)).zoom == -2


def test_a_flight_grows_around_one_place():
    end = Viewport(500, 300, 4, 360, 720)
    assert VIEW.towards(end, 0) == VIEW
    last = VIEW.towards(end, 1)
    assert (last.x, last.y, last.zoom) == near(500, 300, 4)
    half = VIEW.towards(end, 0.5)
    # The place that is at the same pixel at both ends stays there.
    scale0, scale1 = VIEW.scale, end.scale
    x = (end.x * scale1 - VIEW.x * scale0) / (scale1 - scale0)
    assert half.to_widget(x, 0)[0] == pytest.approx(VIEW.to_widget(x, 0)[0])
    # Without zooming it is a straight line.
    assert VIEW.towards(Viewport(530, 270, 1, 360, 720), 0.5).x == 480
