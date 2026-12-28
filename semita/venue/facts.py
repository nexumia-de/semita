"""Which rows of the server's details the app shows."""

import re

# Rows that only editors of the map need, in the server's languages. They
# come from every place, so without this list each page would lead with them.
_INTERNAL = {
    *("id", "slug", "type", "title", "subtitle", "searchable", "can describe", "icon", "color"),
    *("priority", "height", "default height", "outside only", "short label", "altitude"),
    *("x coordinate", "y coordinate", "abbreviation", "secret", "last coordinates update"),
    *(
        "category",
        "kategorie",
        "typ",
        "titel",
        "untertitel",
        "suchbar",
        "beschreibend",
        "farbe",
        "priorität",
        "höhe",
    ),
    *("nur draußen", "kurze bezeichnung", "x-koordinate", "y-koordinate"),
}
# "Title (German)", "Is this B1?"
_PATTERNS = re.compile(r"(title|titel|subtitle|untertitel) \(.*\)|is (this|das) .*\?")


def shown_rows(details):
    """The (label, value) pairs worth reading, without empty ones."""
    return [(label, value) for label, value in details.rows if value and not _internal(label)]


def _internal(label):
    name = label.replace("\u00ad", "").strip().lower()
    return name in _INTERNAL or _PATTERNS.fullmatch(name) is not None
