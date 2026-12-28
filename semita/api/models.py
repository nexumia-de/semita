"""The server's map answers as Python objects (docs/c3nav-api.md). Fields
the app does not use are left out; unknown ones never matter. All lengths
and coordinates are metres, y up."""

from dataclasses import dataclass
from urllib.parse import urlsplit

# What map/locations/ may list; others are for a newer app.
LISTED = frozenset(("level", "space", "area", "poi", "locationgroup", "dynamiclocation"))


@dataclass(frozen=True, slots=True)
class Bounds:
    left: float
    bottom: float
    right: float
    top: float

    @classmethod
    def parse(cls, data):
        (left, bottom), (right, top) = data
        return cls(float(left), float(bottom), float(right), float(top))


@dataclass(frozen=True, slots=True)
class Point:
    level: int
    x: float
    y: float

    @classmethod
    def parse(cls, data):
        level, x, y = data
        return cls(int(level), float(x), float(y))


@dataclass(frozen=True, slots=True)
class Settings:
    initial_bounds: Bounds | None
    initial_level: int | None
    tile_server: str | None  # with trailing slash

    @classmethod
    def parse(cls, data):
        return cls(
            _maybe(Bounds.parse, data.get("initial_bounds")),
            data.get("initial_level"),
            data.get("tile_server") or None,
        )


@dataclass(frozen=True, slots=True)
class Level:
    id: int
    title: str
    short_label: str
    index: str  # for custom_id(), not for tiles
    on_top_of: int | None  # None: a main level, with a button
    altitude: float

    @classmethod
    def parse(cls, data):
        return cls(
            data["id"],
            data["title"],
            data.get("short_label") or data["title"],
            str(data["level_index"]),
            data.get("on_top_of"),
            float(data.get("base_altitude") or 0),
        )


@dataclass(frozen=True, slots=True)
class LabelSettings:
    min_zoom: float
    max_zoom: float
    font_size: int

    @classmethod
    def parse(cls, data):
        low, high = data.get("min_zoom"), data.get("max_zoom")
        return cls(
            -10.0 if low is None else float(low),
            10.0 if high is None else float(high),
            data.get("font_size") or 12,
        )


@dataclass(frozen=True, slots=True)
class Location:
    """A place, a group of places or, with an id like "c:0:262.84:230.82"
    and type "customlocation", a point on the map."""

    id: int | str
    type: str
    slug: str  # the effective one, for links
    title: str
    subtitle: str
    icon: str | None  # Material Symbols name
    add_search: str
    grid_square: str | None
    label: str  # text on the map, if label_settings is set
    label_settings: LabelSettings | None
    point: Point | None  # None for groups and levels
    bounds: Bounds | None
    members: tuple[int, ...]  # of a group
    # Only of a point on the map.
    level: int | None
    space: int | None
    areas: tuple[int, ...]
    nearby: tuple[int, ...]

    @classmethod
    def parse(cls, data):
        title = data["title"]
        return cls(
            data["id"],
            data["locationtype"],
            data["effective_slug"],
            title,
            data.get("subtitle") or "",
            data.get("effective_icon") or data.get("icon"),
            data.get("add_search") or "",
            data.get("grid_square"),
            data.get("label_override") or title,
            _maybe(LabelSettings.parse, data.get("effective_label_settings")),
            _maybe(Point.parse, data.get("point")),
            _maybe(Bounds.parse, data.get("bounds")),
            tuple(data.get("locations") or ()),
            data.get("level"),
            data.get("space"),
            tuple(data.get("areas") or ()),
            tuple(data.get("nearby") or ()),
        )


@dataclass(frozen=True, slots=True)
class Geometry:
    """GeoJSON of a place on one level (None: of a group or a level)."""

    level: int | None
    type: str
    coordinates: list

    @classmethod
    def parse(cls, data):
        shape = data["geometry"]
        if shape is None:
            return None
        return cls(data.get("level"), shape["type"], shape["coordinates"])

    def polygons(self):
        """Each polygon as a list of rings of [x, y], the outer one
        first; empty for points and lines."""
        if self.type == "Polygon":
            return [self.coordinates]
        return self.coordinates if self.type == "MultiPolygon" else []


@dataclass(frozen=True, slots=True)
class PlaceLink:
    id: int
    slug: str
    title: str


@dataclass(frozen=True, slots=True)
class WebLink:
    title: str
    url: str

    @classmethod
    def parse(cls, data):
        """None for an address that is no web page: it is left out."""
        return cls(data["title"], data["url"]) if is_web_address(data["url"]) else None


@dataclass(frozen=True, slots=True)
class Details:
    """`rows` are (label, value) with a text, a tuple of PlaceLink or a
    WebLink."""

    id: int | str
    level: int | None
    external_url: WebLink | None
    rows: tuple[tuple[str, str | tuple[PlaceLink, ...] | WebLink], ...]
    geometry: Geometry | None

    @classmethod
    def parse(cls, data):
        return cls(
            data["id"],
            data.get("level"),
            _maybe(WebLink.parse, data.get("external_url")),
            tuple((label, _row_value(value)) for label, value in data["display"]),
            Geometry.parse(data) if data.get("geometry") else None,
        )


@dataclass(frozen=True, slots=True)
class Updates:
    """The values change when the site or the map does."""

    site: int
    map: str

    @classmethod
    def parse(cls, data):
        return cls(data["last_site_update"], data["last_map_update"])


def is_web_address(url):
    """Whether `url` may go to the browser: http or https with a host. Any
    other scheme would start whatever app takes it."""
    if not isinstance(url, str) or not url.isprintable() or " " in url:
        return False
    try:
        parts = urlsplit(url)
        return parts.scheme in ("http", "https") and bool(parts.hostname)
    except ValueError:
        return False


def parse_levels(data):
    """From the lowest to the highest."""
    return sorted((Level.parse(item) for item in data), key=lambda level: level.altitude)


def parse_locations(data):
    """In the server's order. Entries of an unknown type or without the
    fields every place has are left out."""
    places = []
    for item in data:
        try:
            if item["locationtype"] in LISTED:
                places.append(Location.parse(item))
        except (KeyError, ValueError, TypeError):
            continue
    return places


def custom_id(level, x, y):
    """The id of a point on the map; `level` is the Level."""
    return f"c:{level.index}:{x:.2f}:{y:.2f}"


def _maybe(parse, data):
    return None if data is None else parse(data)


def _row_value(value):
    if isinstance(value, dict):
        if "url" in value:
            return WebLink.parse(value)
        value = [value]
    if not isinstance(value, list):
        return "" if value is None else str(value)
    return tuple(
        PlaceLink(item["id"], item["slug"], item["title"])
        for item in value
        if isinstance(item, dict) and "id" in item
    )
