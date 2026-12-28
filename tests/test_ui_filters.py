"""Filtering the map by categories, in the invented venue."""

from dataclasses import replace

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib  # noqa: E402

from semita.api import Client  # noqa: E402
from semita.ui.categories_page import CategoriesPage  # noqa: E402
from semita.ui.widgets import PlaceRow  # noqa: E402
from tests import demo_venue as demo  # noqa: E402
from tests.test_demo import window  # noqa: E402, F401
from tests.test_ui import inside, until  # noqa: E402

WC, FOOD, LECTURES = 40, 41, 42


def show(app, window, *names):  # noqa: F811
    app.activate_action("show-categories", GLib.Variant("as", names))
    until(lambda: window.venue and window.venue.index)
    until(lambda: window.map.view.width)


def spots(window):  # noqa: F811
    return [(spot.level, spot.icon) for _, spot in window.filters._spots]


def test_a_category_shows_its_places_on_the_level_that_has_them(app, window):  # noqa: F811
    window.state.view = (demo.UPPER, 20, 80, 1)
    show(app, window, "lectures")
    microphone = "audio-input-microphone-symbolic"
    assert sorted(spots(window)) == [(1, microphone)] * 2 + [(2, microphone)] * 2
    assert window.map._spots.boxes(demo.GROUND)
    chip = window.map_page.filter_chip
    assert chip.get_visible()
    assert chip.text == "Lecture Rooms"
    buttons = window.map_page._floors.buttons
    assert all(button.has_css_class("semita-marked") for button in buttons.values())
    assert window.map_page.shown_bar == "search"


def test_several_categories_and_one_that_is_unknown(app, window):  # noqa: F811
    show(app, window, "wc", str(FOOD), "nothing", str(WC))
    assert window.filters.chosen == [WC, FOOD]
    assert window.map_page.filter_chip.text == "2 Categories"
    assert len(spots(window)) == 3


def test_the_map_goes_to_the_level_with_most_places(app, window):  # noqa: F811
    show(app, window, "food")
    assert window.map.level == demo.GROUND
    window.map.set_level(demo.UPPER)
    window.filters.choose([window.venue.by_id[FOOD]])
    assert window.map.level == demo.GROUND
    buttons = window.map_page._floors.buttons
    assert buttons[demo.GROUND].has_css_class("semita-marked")
    assert not buttons[demo.UPPER].has_css_class("semita-marked")


def test_a_tap_on_a_spot_chooses_the_place_and_keeps_the_filter(app, window):  # noqa: F811
    show(app, window, "wc")
    place, spot = next(found for found in window.filters._spots if found[1].level == demo.GROUND)
    window.map.set_level(demo.GROUND)
    # Zoomed out so far that the map shows no name there.
    window.map.set_view(window.map.view.centred(spot.x, spot.y, -2, window.map._insets))
    window.map.emit("tapped", spot.x + 1, spot.y, demo.GROUND)
    assert window.places.place is place
    assert window.filters.chosen == [WC]
    assert window.map._spots.boxes(demo.GROUND)
    window.places.close()
    assert window.map_page.filter_chip.get_visible()


def test_clearing_shows_all_places_again(app, window):  # noqa: F811
    show(app, window, "wc")
    assert window.map._insets.top
    window.activate_action("win.clear-categories")
    assert window.filters.chosen == []
    assert not window.map_page.filter_chip.get_visible()
    assert not window.map._spots.boxes(demo.GROUND) + window.map._spots.boxes(demo.UPPER)
    assert not window.map._insets.top
    assert not any(
        b.has_css_class("semita-marked") for b in window.map_page._floors.buttons.values()
    )
    assert not window.lookup_action("clear-categories").get_enabled()


def test_the_page_toggles_categories_and_leads_to_the_map(app, window):  # noqa: F811
    show(app, window, "wc")
    app.activate_action("categories")
    until(lambda: isinstance(window.navigation.get_visible_page(), CategoriesPage))
    page = window.navigation.get_visible_page()
    rows = {row.place.id: row for row in inside(page, PlaceRow)}
    assert len(rows) == len(demo.GROUPS)
    assert page._checks[WC][1].get_opacity() == 1
    assert page._checks[LECTURES][1].get_opacity() == 0
    page._list.emit("row-activated", rows[LECTURES])
    page._list.emit("row-activated", rows[WC])
    assert window.filters.chosen == [LECTURES]
    assert page._checks[WC][1].get_opacity() == 0
    window.activate_action("win.show-categories")
    until(lambda: window.navigation.get_visible_page() is window.map_page)
    assert window.map_page.filter_chip.text == "Lecture Rooms"


def test_another_server_starts_without_a_filter(app, window):  # noqa: F811
    show(app, window, "wc")
    window.open(Client(window.client.server, "en"))
    assert window.filters.chosen == []
    assert not window.map_page.filter_chip.get_visible()
    until(lambda: window.venue and window.venue.index)
    assert not window.map._spots.boxes(demo.GROUND)


def test_a_moving_place_is_never_a_spot(app, window):  # noqa: F811
    show(app, window, "wc")
    venue = window.venue
    person = replace(venue.by_id[14], type="dynamiclocation")
    venue.by_id[14] = person
    window.filters.refresh()
    assert person not in [place for place, _ in window.filters._spots]
    assert len(spots(window)) == 1
