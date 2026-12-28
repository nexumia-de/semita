"""Texts for errors, without how it happened (phosh-toolkit docs/design.md,
P6), and the server's words as titles."""

_TEXTS = {
    "offline": "No connection to the map server",
    "server": "The map server has a problem",
    "not-found": "The map server does not know this place any more",
    "refused": "The map server refused the request",
}


def problem(error):
    """One line for a banner or toast. `error` may be a bug, too."""
    return _TEXTS.get(getattr(error, "kind", None), "Something went wrong")


def capitalised(text):
    """The server writes "stairs" and "open in Hub"."""
    return text[:1].upper() + text[1:]
