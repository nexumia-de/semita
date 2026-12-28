"""Times of the schedule as texts. English names: the app has no
translations yet, and the system's would mix two languages."""

_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def clock(moment):
    return f"{moment.hour:02}:{moment.minute:02}"


def day_name(moment):
    """ "Mon 28" """
    return f"{_DAYS[moment.weekday()]} {moment.day}"


def span(event):
    """ "Mon 28 Dec, 14:00 – 15:00" """
    start = event.start
    return f"{day_name(start)} {_MONTHS[start.month - 1]}, {clock(start)} – {clock(event.end)}"


def coming(events, now):
    """(when, event) for the first of `events` (in the order of their start)
    that runs or is still to come, e.g. ("Now until 15:00", event). None
    when all are over."""
    event = next((event for event in events if event.end > now), None)
    if event is None:
        return None
    if event.start <= now:
        return f"Now until {clock(event.end)}", event
    start = event.start.astimezone(now.tzinfo)
    if start.date() == now.date():
        return f"Next at {clock(start)}", event
    return f"Next on {day_name(start)} at {clock(start)}", event
