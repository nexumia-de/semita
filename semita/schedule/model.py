"""A schedule in the format of the c3voc schedule.json as Python objects
(docs/schedule.md). Fields the app does not use are left out."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from semita.api.models import is_web_address


@dataclass(frozen=True, slots=True)
class Room:
    name: str  # what the events call it
    guid: str
    assembly: str  # name of who runs it
    assembly_guid: str
    assembly_slug: str

    @classmethod
    def parse(cls, data):
        assembly = data.get("assembly") or {}
        return cls(
            data["name"],
            data.get("guid") or "",
            assembly.get("name") or "",
            assembly.get("guid") or "",
            assembly.get("slug") or "",
        )


@dataclass(frozen=True, slots=True)
class Event:
    id: str
    title: str
    subtitle: str
    start: datetime  # with the time zone of the event
    end: datetime
    room: str
    track: str
    kind: str
    language: str
    abstract: str
    people: tuple[str, ...]
    url: str | None  # its web page

    @classmethod
    def parse(cls, data):
        start = datetime.fromisoformat(data["date"])
        if start.tzinfo is None:
            raise ValueError("an event without a time zone")
        hours, _, minutes = data["duration"].partition(":")
        people = (person.get("public_name") or person.get("name") for person in data["persons"])
        url = data.get("url")
        return cls(
            str(data.get("guid") or data["id"]),
            data["title"],
            data.get("subtitle") or "",
            start,
            start + timedelta(hours=int(hours), minutes=int(minutes or 0)),
            data["room"],
            data.get("track") or "",
            data.get("type") or "",
            data.get("language") or "",
            (data.get("abstract") or data.get("description") or "").strip(),
            tuple(name for name in people if name),
            url if url and is_web_address(url) else None,
        )

    def runs_at(self, moment):
        return self.start <= moment < self.end


@dataclass(frozen=True, slots=True)
class Day:
    """A day of the event; it can end after midnight."""

    number: int
    start: datetime
    end: datetime

    @classmethod
    def parse(cls, data):
        return cls(
            int(data["index"]),
            datetime.fromisoformat(data["day_start"]),
            datetime.fromisoformat(data["day_end"]),
        )

    def holds(self, moment):
        return self.start <= moment < self.end


@dataclass(frozen=True, slots=True)
class Schedule:
    """`events` are in the order of their start, then of their room."""

    title: str
    days: tuple[Day, ...]
    rooms: tuple[Room, ...]
    events: tuple[Event, ...]

    def of_day(self, day):
        return [event for event in self.events if day.holds(event.start)]

    def day_at(self, moment):
        """The day that `moment` is part of, else the next one, else the
        last. None for a schedule without days."""
        for day in self.days:
            if moment < day.end:
                return day
        return self.days[-1] if self.days else None


def parse(data):
    """A Schedule of the decoded file. ValueError, KeyError or TypeError
    for anything else."""
    conference = data["schedule"]["conference"]
    events = [
        Event.parse(event)
        for day in conference["days"]
        for listed in day["rooms"].values()
        for event in listed
    ]
    events.sort(key=lambda event: (event.start, event.room, event.title))
    return Schedule(
        conference.get("title") or "",
        tuple(sorted((Day.parse(day) for day in conference["days"]), key=lambda day: day.start)),
        tuple(Room.parse(room) for room in conference.get("rooms") or ()),
        tuple(events),
    )
