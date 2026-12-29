"""When a drag on a row is a pull to the left, and when letting go counts."""

import pytest

from semita.ui.sliding_row import SlidingRow
from semita.ui.swipe import ENOUGH, START, counts, distance, is_pull


@pytest.mark.parametrize(
    ("dx", "dy", "pull"),
    [
        (0, 0, None),
        (-START + 1, 0, None),  # too short to tell
        (-START, 0, True),
        (-100, 49, True),
        (-100, -49, True),
        (-100, 50, False),  # slanted, it may be meant to scroll
        (-5, 40, False),
        (0, -START, False),
        (START, 0, False),  # the swipe back
    ],
)
def test_only_a_drag_clearly_to_the_left_is_one(dx, dy, pull):
    assert is_pull(dx, dy) is pull


def test_the_row_starts_where_the_drag_became_one():
    assert [distance(dx) for dx in (100, 0, -START, -START - 1)] == [0, 0, 0, 1]


def test_letting_go_counts_from_a_distance_on():
    assert not counts(-START - ENOUGH + 1)
    assert counts(-START - ENOUGH)
    assert not counts(START + ENOUGH)
    # Before the row stops: the star can be seen to change.
    assert ENOUGH < SlidingRow.ROOM
