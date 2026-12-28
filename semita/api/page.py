"""What only the server's web page tells: the names of the Wi-Fi networks
it finds positions with (docs/c3nav-api.md, "Known only from the web
page")."""

import json
from html.parser import HTMLParser


class _Main(HTMLParser):
    """`found`: the attributes of the page's <main class="map">."""

    def __init__(self):
        super().__init__()
        self.found = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "main" and "data-state" in attributes:
            self.found = attributes


def wifi_names(body):
    """The names in the page `body`, empty if it has none. ValueError if
    it is not c3nav's map page, e.g. the login page of a Wi-Fi."""
    main = _Main()
    main.feed(body.decode("utf-8", "replace"))
    if main.found is None:
        raise ValueError("not the map page")
    names = json.loads(main.found.get("data-ssids") or "[]")
    if not isinstance(names, list):
        raise ValueError("not a list of names")
    return tuple(name for name in names if isinstance(name, str) and name)
