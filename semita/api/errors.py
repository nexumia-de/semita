"""The errors a caller has to know. `kind` is for a switch in the UI; it
also tells phosh_toolkit.tasks that the error is expected."""

from phosh_toolkit import http


class ApiError(Exception):
    kind = "error"

    def __init__(self, message, status=0):
        super().__init__(message)
        self.status = status


class Offline(ApiError):
    """The server was not reached: no network, timeout, no trusted
    connection, or a Wi-Fi's login page answered instead."""

    kind = "offline"


class ServerError(ApiError):
    """The server failed (5xx) or sent something the app cannot read."""

    kind = "server"


class NotFound(ApiError):
    kind = "not-found"


class Refused(ApiError):
    """The server understood the request and does not allow it."""

    kind = "refused"


class Cancelled(ApiError):
    kind = "cancelled"


def from_http(error):
    """The ApiError for a phosh_toolkit HttpError."""
    if error.kind == http.CANCELLED:
        return Cancelled(str(error))
    if error.kind in (http.NETWORK, http.TLS, http.PROXY_LOGIN):
        return Offline(str(error))
    if error.status in (404, 410):
        return NotFound("Not found", error.status)
    if error.kind == http.SERVER and not 400 <= error.status < 500:
        return ServerError(str(error), error.status)
    if error.status in (408, 429):
        return ServerError(str(error), error.status)
    return Refused(f"Refused by the server ({error.status})", error.status)
