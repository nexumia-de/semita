"""The categories the user filters by: every place of them is a spot on
the map until the filter is cleared."""

import math

from semita.map import Spot
from semita.ui import icons
from semita.ui.categories_page import CategoriesPage
from semita.venue.venue import MOVING

# Pixels of the map that the chip covers at its upper edge.
CHIP = 68


class Filters:
    """`window` has `venue`, `map`, `map_page`, `navigation` and `places`.
    `chosen` are the ids of the categories, in the order they were
    chosen. Nothing of this is kept between two starts."""

    def __init__(self, window):
        self._window = window
        self.chosen = []
        self._spots = []  # (place, Spot)

    @property
    def categories(self):
        """The chosen ones the server still has."""
        venue = self._window.venue
        known = {group.id: group for group in venue.categories} if venue else {}
        return [known[chosen] for chosen in self.chosen if chosen in known]

    def toggle(self, category):
        if category.id in self.chosen:
            self.chosen.remove(category.id)
        else:
            self.chosen.append(category.id)
        self.refresh()

    def choose(self, categories):
        """Only these, and over to the map."""
        self.chosen = [category.id for category in categories]
        self.refresh()
        self.show_on_map()

    def clear(self, *_):
        self.chosen = []
        self.refresh()

    def refresh(self):
        """The spots and the chip for what is chosen and known now."""
        window = self._window
        if window.map is None:
            return
        venue, categories = window.venue, self.categories
        self._spots, seen = [], set()
        for category in categories:
            for place in venue.members(category):
                # Never a moving place: it can be where a person is.
                if place.type == MOVING or place.point is None or place.id in seen:
                    continue
                seen.add(place.id)
                level = venue.main_level(place.point.level)
                icon = icons.for_spot(category) or icons.for_spot(place)
                self._spots.append((place, Spot(level, place.point.x, place.point.y, icon)))
        window.map.set_spots([spot for _, spot in self._spots])
        window.map.set_insets(top=CHIP if categories else 0)
        window.map_page.filter_chip.show_categories(categories)
        # Places on the other levels are not seen otherwise.
        window.map_page.mark_levels({spot.level for _, spot in self._spots}, "has places shown")
        window.enable("clear-categories", bool(categories))
        window.enable("show-categories", bool(categories))

    def show_on_map(self, *_):
        """The map with all spots of one level: the shown one if it has
        some, else the one with most."""
        window = self._window
        window.navigation.pop_to_tag("map")
        found = window.venue.extent([spot for _, spot in self._spots], window.map.level)
        if found:
            level, bounds = found
            window.map.fit(bounds, level)
        elif self.chosen:
            window.toast("These places are not on the map")

    def place_at(self, level, x, y, reach):
        """The place whose spot is within `reach` metres, or None."""
        best, distance = None, reach
        for place, spot in self._spots:
            away = math.hypot(spot.x - x, spot.y - y)
            if spot.level == level and away <= distance:
                best, distance = place, away
        return best

    def open_page(self, *_):
        window = self._window
        window.navigation.push(CategoriesPage(lambda: window.venue, self))
