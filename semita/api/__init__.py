"""The c3nav server: requests, their cache and typed answers. No GTK.

Everything here blocks, so call it on a worker (`follow` or
`phosh_toolkit.tasks.run`), never on the main loop (docs/api-client.md)."""

from semita.api.address import DEFAULT_ADDRESS, AddressError
from semita.api.client import Client
from semita.api.errors import ApiError, Cancelled, NotFound, Offline, Refused, ServerError
from semita.api.follow import follow
from semita.api.search import SearchIndex

__all__ = [
    "DEFAULT_ADDRESS",
    "AddressError",
    "ApiError",
    "Cancelled",
    "Client",
    "NotFound",
    "Offline",
    "Refused",
    "SearchIndex",
    "ServerError",
    "follow",
]
