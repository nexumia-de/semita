"""A schedule in the format of the c3voc schedule.json as Python objects
(docs/schedule.md). Fields the app does not use are left out."""

import contextlib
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
            _text(data["name"]),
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
        start = _moment(data["date"])
        people = (
            person.get("public_name") or person.get("name") for person in data.get("persons") or ()
        )
        url = data.get("url")
        return cls(
            str(data.get("guid") or data["id"]),
            _text(data["title"]),
            data.get("subtitle") or "",
            start,
            start + _duration(data["duration"]),
            _text(data["room"]),
            data.get("track") or "",
            data.get("type") or "",
            data.get("language") or "",
            (data.get("abstract") or data.get("description") or "").strip(),
            tuple(name for name in people if isinstance(name, str) and name),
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
        return cls(int(data["index"]), _moment(data["day_start"]), _moment(data["day_end"]))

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
    events = []
    for day in conference["days"]:
        for listed in day["rooms"].values():
            for event in listed:
                # One event the app cannot read does not take the others away.
                with contextlib.suppress(ValueError, KeyError, TypeError, AttributeError):
                    events.append(Event.parse(event))
    events.sort(key=lambda event: (event.start, event.room, event.title))
    return Schedule(
        conference.get("title") or "",
        tuple(sorted((Day.parse(day) for day in conference["days"]), key=lambda day: day.start)),
        tuple(_rooms(conference.get("rooms") or ())),
        tuple(events),
    )


def _rooms(listed):
    for room in listed:
        with contextlib.suppress(ValueError, KeyError, TypeError, AttributeError):
            yield Room.parse(room)


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("a name is missing")
    return value


def _moment(text):
    """A time with its offset: one without cannot be compared with now."""
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("a time without a time zone")
    return moment


def _duration(text):
    """ "HH:MM", or "D:HH:MM" for more than a day."""
    parts = [int(part) for part in text.split(":")]
    if len(parts) not in (2, 3) or min(parts) < 0:
        raise ValueError("no duration")
    *days, hours, minutes = parts
    return timedelta(days=sum(days), hours=hours, minutes=minutes)
