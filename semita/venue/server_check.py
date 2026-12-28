"""Whether a map answers at an address, before the app switches to it."""

from phosh_toolkit.route import AddressError

from semita.api import Client, NotFound, Offline, Refused


class NoServer(Exception):
    """The text is for the user."""

    kind = "no-server"


def checked_client(text):
    """The Client for an address as typed. Blocks; raises NoServer."""
    try:
        client = Client(text)
    except AddressError as error:
        raise NoServer(str(error).rstrip(".")) from None
    try:
        client.settings()
        # Any JSON object reads as settings, but not as the map's bounds.
        client.bounds()
    except Offline:
        raise NoServer("Nothing answers at this address, or there is no network") from None
    except NotFound:
        raise NoServer("There is no c3nav map at this address") from None
    except Refused:
        raise NoServer("This server does not let the app read its map") from None
    except Exception as error:
        if not hasattr(error, "kind"):
            raise
        raise NoServer("There is no c3nav map at this address, or it has a problem") from None
    return client
