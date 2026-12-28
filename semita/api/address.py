"""The address of a c3nav server, as typed and as a folder name."""

import hashlib
import re
from urllib.parse import urlsplit

from phosh_toolkit.route import AddressError, normalize

DEFAULT_ADDRESS = "https://40c3.c3nav.de"
_LOOPBACK = ("localhost", "127.0.0.1", "::1")


def is_private(url):
    """Nobody on the way can read or change a request to `url`."""
    parts = urlsplit(url)
    return parts.scheme == "https" or parts.hostname in _LOOPBACK


def clean(text):
    """The base URL for what the user typed: https (http for localhost
    only), without trailing slash. Raises AddressError with a text to
    show."""
    try:
        address = normalize(text)
    except AddressError:
        raise
    except ValueError:  # of urlsplit, for "http://[" (phosh-toolkit)
        raise AddressError("This is not an address") from None
    if not is_private(address):
        raise AddressError("Use an address with https")
    parts = urlsplit(address)
    path = re.sub(r"/api(/v2)?$", "", parts.path)
    return f"{parts.scheme}://{parts.netloc.lower()}{path}"


def folder(address):
    """Name of the server's cache folder: its host, with a checksum when
    the address has more than that."""
    parts = urlsplit(address)
    host = re.sub(r"[^a-z0-9.-]", "_", parts.hostname)
    if address == f"https://{host}" and host.strip("."):
        return host
    return f"{host}-{hashlib.sha256(address.encode()).hexdigest()[:8]}"


def host(address):
    """What to call the server on screen."""
    return urlsplit(address).netloc
