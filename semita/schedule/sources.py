"""Where the schedule of a server's event is. A c3nav server does not say
(docs/schedule.md), so the events the app knows are listed here."""

from semita.api import address

KNOWN = {
    "40c3.c3nav.de": "https://api.events.ccc.de/congress/2026/schedule.json",
}


def schedule_address(server):
    """The address of the schedule for the map at `server`, or None."""
    return KNOWN.get(address.host(server))
