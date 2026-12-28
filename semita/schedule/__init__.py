"""The event's schedule: what happens when and in which room. No GTK.
(docs/schedule.md)"""

from semita.schedule.model import Day, Event, Room, Schedule, parse
from semita.schedule.rooms import match

__all__ = ["Day", "Event", "Room", "Schedule", "match", "parse"]
