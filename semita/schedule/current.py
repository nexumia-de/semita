"""Where the current time is in a timeline. Moments are compared, not what
clocks show: the device may be in another time zone than the event."""


def current_day(listed, now):
    """The Day to open, of `listed`, pairs of a Day and its events: the one
    that is on or comes next and is not all over, else the last one with
    events. None if no day has any."""
    listed = [(day, events) for day, events in listed if events]
    for day, events in listed:
        if day.end > now and any(event.end > now for event in events):
            return day
    return listed[-1][0] if listed else None


def current_event(events, now):
    """The one to start reading at, of `events` (at least one, in the order
    of their start): the first still running of those that began last, else
    the next to come, else the last one.

    Not simply the first still running: a workshop of twelve hours would
    hold the timeline at the morning until the evening."""
    latest = max((event.start for event in events if event.start <= now), default=now)
    ahead = (event for event in events if event.start >= latest and event.end > now)
    return next(ahead, events[-1])
