"""Texts for errors, without how it happened (phosh-toolkit docs/design.md,
P6), and the server's words as titles."""

from semita.position import Reason, State

_TEXTS = {
    "offline": "No connection to the map server",
    "server": "The map server has a problem",
    "not-found": "The map server does not know this place any more",
    "refused": "The map server refused the request",
    "storage": "No room to store the offline map",
}


# A toast has room for about 32 characters at 360 px.
_NO_POSITION = {
    State.NOT_AT_VENUE: "No Wi-Fi of the event in reach",
    Reason.NO_NETWORK_MANAGER: "Not possible on this system",
    Reason.NO_WIFI: "This device has no Wi-Fi",
    Reason.WIFI_OFF: "Turn on Wi-Fi to be found",
    Reason.DENIED: "The system blocks Wi-Fi scans",
    Reason.OFFLINE: "No connection to the map server",
    Reason.SERVER: "The server finds no positions",
    Reason.REFUSED: "The map server refused",
}


def no_position(locator):
    """Why the Locator has no position, or None while it may still find it."""
    return _NO_POSITION.get(locator.reason or locator.state)


def size(count):
    """Bytes for people: "850 kB", "16 MB"."""
    if count < 1_000_000:
        return f"{round(count / 1000)} kB"
    return f"{round(count / 1_000_000)} MB"


def problem(error):
    """One line for a banner or toast. `error` may be a bug, too."""
    return _TEXTS.get(getattr(error, "kind", None), "Something went wrong")


def capitalised(text):
    """The server writes "stairs" and "open in Hub"."""
    return text[:1].upper() + text[1:]
