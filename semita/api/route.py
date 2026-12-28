"""A route from the server and the options for it (docs/routing.md)."""

from dataclasses import dataclass, field, replace

from semita.api.models import Location

_WAYTYPE = "waytype_"


@dataclass(frozen=True, slots=True)
class RouteOptions:
    mode: str = "fastest"
    walk_speed: str = "default"
    restrictions: str = "normal"
    way_types: dict[str, str] = field(default_factory=dict)  # way type id: choice

    @classmethod
    def parse(cls, data):
        return cls(
            data.get("mode") or "fastest",
            data.get("walk_speed") or "default",
            data.get("restrictions") or "normal",
            {str(key): value for key, value in (data.get("way_types") or {}).items()},
        )

    def with_choice(self, name, choice):
        """A copy with the choice for an OptionField of that name."""
        if name.startswith(_WAYTYPE):
            key = name.removeprefix(_WAYTYPE)
            return replace(self, way_types={**self.way_types, key: choice})
        return replace(self, **{name: choice})

    def choice(self, name):
        """The choice for an OptionField of that name, or None."""
        if name.startswith(_WAYTYPE):
            return self.way_types.get(name.removeprefix(_WAYTYPE))
        return getattr(self, name, None)

    def to_json(self):
        return {
            "mode": self.mode,
            "walk_speed": self.walk_speed,
            "restrictions": self.restrictions,
            "way_types": self.way_types,
        }


@dataclass(frozen=True, slots=True)
class OptionField:
    """One row of a page with route options, in the server's words."""

    name: str
    label: str
    choices: tuple[tuple[str, str], ...]  # (name, title)
    value: str

    @classmethod
    def parse(cls, data):
        choices = tuple((choice["name"], choice["title"]) for choice in data["choices"])
        return cls(data["name"], data["label"], choices, data["value"])


@dataclass(frozen=True, slots=True)
class RouteItem:
    """A point the route goes to, on `level`. `on_top_of` is the main
    level that an intermediate one lies on."""

    x: float
    y: float
    altitude: float
    level: int
    on_top_of: int | None
    enters_level: bool
    enters_space: int | None
    waytype: int | None  # of the way to here; None: walking
    instructions: tuple[tuple[str, str], ...]  # (icon, text)


@dataclass(frozen=True, slots=True)
class Route:
    origin: Location
    destination: Location
    distance: float  # metres
    duration: float  # seconds
    distance_text: str
    duration_text: str
    summary: str
    options_summary: str
    items: tuple[RouteItem, ...]
    options: RouteOptions
    form: tuple[OptionField, ...]


@dataclass(frozen=True, slots=True)
class NoRoute:
    """The server found no way; `message` is its text for the user."""

    message: str


def parse_answer(data):
    result = data.get("result")
    if result is None:
        return NoRoute(data["error"])
    return Route(
        Location.parse(result["origin"]),
        Location.parse(result["destination"]),
        result["distance"],
        result["duration"],
        result["distance_str"],
        result["duration_str"],
        result["summary"],
        result.get("options_summary") or "",
        _items(result["items"]),
        RouteOptions.parse(data["options"]),
        tuple(OptionField.parse(item) for item in data.get("options_form") or ()),
    )


def _items(data):
    items = []
    level = None  # the server names it only where it changes
    for item in data:
        level = item["level"] or level
        x, y, altitude = item["coordinates"]
        items.append(
            RouteItem(
                x,
                y,
                altitude,
                level["id"],
                level.get("on_top_of"),
                item["level"] is not None,
                (item.get("space") or {}).get("id"),
                (item.get("waytype") or {}).get("id"),
                tuple((icon, text) for icon, text in item.get("descriptions") or ()),
            )
        )
    return tuple(items)
