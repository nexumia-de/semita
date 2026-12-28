"""An invented schedule for the invented venue of demo_venue.py, in the
format of the c3voc schedule.json. Its two days are today and tomorrow, so
that something runs whenever the demo is looked at."""

from datetime import datetime, timedelta, timezone

ZONE = timezone(timedelta(hours=1))
# The hour a day of the event begins and ends at.
DAY_START = 6

# room, start, minutes, title, track, people; "+" before the start: tomorrow
EVENTS = (
    ("Hall 1", "10:00", 30, "Opening", "Community", ("Ada",)),
    ("Somewhere Else", "10:00", 720, "Repair Table, Open All Day", "", ()),
    ("Hall 1", "11:00", 60, "Maps of Buildings Nobody Has Drawn Yet", "Science", ("Lin", "Noor")),
    ("Hall 2", "11:00", 40, "Finding the Way Without a Satellite", "Hardware", ("Tomé",)),
    ("Workshop A", "11:30", 90, "Solder Your First Badge", "", ()),
    ("Lecture Room 4", "12:30", 60, "A Short History of Door Signs", "Art and Culture", ("Mika",)),
    ("Hall 1", "14:00", 60, "What the Stairs Know About You", "Security", ("Ruth",)),
    ("Hall 2", "14:00", 40, "Tiles All the Way Down", "Hardware", ("Idris",)),
    ("Lecture Room 5", "14:30", 30, "Lightning Talks", "Community", ()),
    ("Workshop B", "15:00", 120, "Paper Maps for Beginners", "", ("Sanne",)),
    ("Lecture Room 4", "15:30", 60, "Quiet Rooms and Why They Matter", "Community", ("Oke",)),
    ("Hall 1", "16:00", 60, "Lost and Found: a Year of Statistics", "Science", ("Bea",)),
    ("Hall 2", "17:00", 40, "Wi-Fi That Tells You Where You Are", "Security", ("Juno",)),
    ("Hall 1", "20:30", 90, "The Great Quiz", "Entertainment", ("Ada", "Lin")),
    ("Somewhere Else", "22:00", 120, "Music Until Late", "", ()),
    ("Hall 1", "+11:00", 60, "Elevators: a Love Story", "Hardware", ("Tomé",)),
    ("Hall 2", "+11:00", 40, "How to Read a Floor Plan", "Science", ("Noor",)),
    ("Workshop A", "+13:00", 90, "Build a Compass", "", ("Sanne",)),
    ("Hall 1", "+16:00", 45, "Closing", "Community", ("Ada",)),
)
ROOMS = tuple(dict.fromkeys(event[0] for event in EVENTS))


def build(today=None):
    """The schedule as the data of a schedule.json; `today`: a date."""
    today = today or datetime.now(ZONE).date()
    first = datetime(today.year, today.month, today.day, DAY_START, tzinfo=ZONE)
    days = []
    for number in range(2):
        start = first + timedelta(days=number)
        mark = "+" if number else ""
        rooms = {room: [] for room in ROOMS}
        for count, (room, begin, minutes, title, track, people) in enumerate(EVENTS):
            if begin.startswith("+") != bool(number):
                continue
            hour, minute = map(int, begin.removeprefix(mark).split(":"))
            rooms[room].append(
                {
                    "guid": f"demo-event-{count}",
                    "id": count,
                    "date": start.replace(hour=hour, minute=minute).isoformat(),
                    "start": begin.removeprefix(mark),
                    "duration": f"{minutes // 60:02}:{minutes % 60:02}",
                    "room": room,
                    "title": title,
                    "subtitle": None,
                    "track": track or None,
                    "type": "Talk" if track else "Workshop",
                    "language": "en",
                    "abstract": f"An invented event for the demo: {title.lower()}.",
                    "description": "",
                    "persons": [{"name": name, "public_name": name} for name in people],
                    "url": f"https://map.example.org/event/{count}/",
                }
            )
        days.append(
            {
                "index": number + 1,
                "date": start.date().isoformat(),
                "day_start": start.isoformat(),
                "day_end": (start + timedelta(days=1)).isoformat(),
                "rooms": rooms,
            }
        )
    return {
        "schedule": {
            "version": "demo",
            "conference": {
                "acronym": "demo",
                "title": "Demo Event",
                "rooms": [{"name": room, "guid": f"demo-room-{room}"} for room in ROOMS],
                "days": days,
            },
        }
    }
