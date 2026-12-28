"""An invented venue for the demo (SEMITA_DEMO) and the release
screenshots. No room, name or measure is from a real map: the licence of
those is not known (docs/c3nav-api.md). Metres, y up."""

from typing import NamedTuple

GROUND, UPPER = 1, 2
LEVELS = {GROUND: "0", UPPER: "1"}
# What the map shows at the start, and all there is.
START = (0, 0, 150, 170)
BOUNDS = (-200, -200, 350, 370)


class Room(NamedTuple):
    id: int
    slug: str
    title: str
    level: int
    kind: str  # for the colour (floor_plan.py); "area": part of another room
    box: tuple  # left, bottom, right, top
    icon: str | None = None
    label: str | None = None  # on the map; None: no name there
    small: bool = False  # the name shows from a closer zoom on
    words: str = ""  # more to search for


ROOMS = (
    Room(10, "hall-1", "Hall 1", GROUND, "hall", (5, 95, 62, 165), None, "Hall 1", words="stage"),
    Room(11, "hall-2", "Hall 2", GROUND, "hall", (88, 110, 145, 165), None, "Hall 2"),
    Room(12, "hall-3", "Assembly Hall", GROUND, "quiet", (5, 20, 62, 70), None, "Assemblies"),
    Room(13, "cafe", "Café", GROUND, "food", (88, 95, 118, 110), "restaurant", "Café", True),
    Room(14, "wc-0", "Toilets Level 0", GROUND, "service", (118, 95, 134, 110), "wc", "WC", True),
    Room(15, "elevator", "Elevator", GROUND, "stairs", (134, 95, 145, 110), "elevator"),
    Room(16, "workshop-a", "Workshop A", GROUND, "workshop", (88, 45, 116, 70), None, "A", True),
    Room(17, "workshop-b", "Workshop B", GROUND, "workshop", (116, 45, 145, 70), None, "B", True),
    Room(
        *(18, "first-aid", "First Aid", GROUND, "help", (88, 20, 112, 45)),
        *("local_hospital", "First Aid", True, "doctor medic"),
    ),
    Room(19, "cloakroom", "Cloakroom", GROUND, "service", (112, 20, 145, 45), None, "Coats", True),
    Room(20, "stairs-west", "Stairs West", GROUND, "stairs", (30, 70, 46, 78)),
    Room(
        *(21, "info-desk", "Info Desk", GROUND, "area", (92, 73, 106, 79)),
        *("info", "Info Desk", True, "help lost and found"),
    ),
    Room(30, "room-4", "Lecture Room 4", UPPER, "hall", (88, 95, 145, 165), None, "Room 4"),
    Room(31, "room-5", "Lecture Room 5", UPPER, "hall", (5, 95, 62, 140), None, "Room 5"),
    Room(32, "quiet-room", "Quiet Room", UPPER, "quiet", (5, 140, 62, 165), "volume_off", "Quiet"),
    Room(33, "wc-1", "Toilets Level 1", UPPER, "service", (62, 145, 88, 165), "wc", "WC", True),
    Room(34, "stairs-west-1", "Stairs West Level 1", UPPER, "stairs", (30, 70, 46, 78)),
)
# id, slug, title, icon, further words, members
GROUPS = (
    (40, "wc", "Toilets", "wc", "bathroom restroom WC", (14, 33)),
    (41, "food", "Food and Drinks", "restaurant", "eat coffee", (13,)),
    (42, "lectures", "Lecture Rooms", "record_voice_over", "talk", (10, 11, 30, 31)),
    (43, "workshops", "Workshops", "category", "", (16, 17)),
    (44, "help", "Help", "info", "", (21, 18)),
)

# For the drawing only.
BUILDINGS = {GROUND: ((5, 5, 145, 165),), UPPER: ((5, 70, 145, 165),)}
DOORS = {
    GROUND: (
        *((28, 94, 36, 96), (61, 120, 63, 128), (61, 40, 63, 48), (28, 69, 29, 71)),
        *((96, 94, 100, 96), (124, 94, 127, 96), (138, 94, 141, 96), (87, 130, 89, 138)),
        *((98, 69, 102, 71), (128, 69, 132, 71), (87, 30, 89, 34), (120, 19, 124, 21)),
        *((70, 4, 80, 6), (45, 71, 47, 77)),
    ),
    UPPER: ((99, 94, 105, 96), (28, 94, 34, 96), (61, 150, 63, 154), (29, 71, 31, 77)),
}


def _seats(left, bottom, right, top, colour="#a9c3e6", gap=4):
    """Rows of seats with an aisle in the middle."""
    middle = (left + right) / 2
    for number in range(int((top - bottom) / gap)):
        y = bottom + number * gap
        yield (left, y, middle - 2, y + 1.6), colour
        yield (middle + 2, y, right, y + 1.6), colour


def _tables(left, bottom, right, top, colour="#b9cfa2"):
    for column in range(int((right - left) / 12)):
        for row in range(int((top - bottom) / 9)):
            x, y = left + column * 12, bottom + row * 9
            yield (x, y, x + 8, y + 3.5), colour


def _steps(left, bottom, right, top):
    for number in range(1, int((right - left) / 2)):
        yield (left + number * 2, bottom, left + number * 2 + 0.4, top), "#8f8a99"


FITTINGS = {
    GROUND: (
        *_seats(12, 104, 55, 148),
        ((18, 153, 49, 161), "#8fb0dc"),
        *_seats(95, 117, 138, 150),
        ((101, 154, 132, 161), "#8fb0dc"),
        *_tables(10, 25, 60, 68),
        *_seats(92, 50, 112, 66, "#c4a9e4"),
        *_seats(120, 50, 141, 66, "#c4a9e4"),
        *_steps(30, 71, 46, 77),
        ((92, 105, 114, 107), "#eab07c"),
    ),
    UPPER: (
        *_seats(95, 104, 138, 148),
        ((101, 153, 132, 161), "#8fb0dc"),
        *_seats(12, 102, 55, 128),
        *_tables(10, 146, 60, 160),
        *_steps(30, 71, 46, 77),
    ),
}

# The one route the demo knows: Info Desk to Lecture Room 4. x, y, level,
# way type (1: stairs), instructions.
ROUTE = (
    (97, 80, GROUND, None, ()),
    (92, 84, None, None, ()),
    (56, 84, None, None, ()),
    (50, 74, None, None, (("more_vert", "Go to Stairs West."),)),
    (46, 74, None, None, ()),
    (30, 74, UPPER, 1, (("stairs-up.svg", "Take the stairs upwards to Level 1."),)),
    (23, 74, None, None, ()),
    (23, 84, None, None, (("more_vert", "Go to Foyer Level 1."),)),
    (98, 84, None, None, ()),
    (102, 96, None, None, (("more_vert", "Go to Lecture Room 4."),)),
    (112, 101, None, None, (("done", "You have reached your destination."),)),
)
