"""Actions of the application that open a state of the app from outside:
`gapplication action`, keyboard shortcuts and the release screenshots.
Actions of a window are not on D-Bus, those of the application are."""

from gi.repository import Gio, GLib


def install(app):
    """Adds the actions of docs/commands.md to `app`."""
    for name, kind, call in (
        ("search", "s", _search),
        ("show-place", "s", _show_place),
        ("categories", None, _categories),
        ("show-categories", "as", _show_categories),
        ("schedule", "s", _schedule),
        ("show-route", "(ss)", _show_route),
        ("show-route-steps", None, _show_steps),
        ("locate", None, _locate),
        ("preferences", None, _preferences),
    ):
        action = Gio.SimpleAction.new(name, kind and GLib.VariantType(kind))
        action.connect("activate", _run, app, call)
        app.add_action(action)


def _run(_action, value, app, call):
    """In the window, as soon as it knows the places."""
    if app.props.active_window is None:
        app.activate()
    window = app.props.active_window
    values = () if value is None else value.unpack()
    values = (values,) if isinstance(values, str) else values
    window.when_ready(lambda: call(window, *values))


def _search(window, text):
    window.search(text=text)


def _show_place(window, name):
    if place := _place(window, name):
        window.navigation.pop_to_tag("map")
        window.places.choose(place)


def _categories(window):
    window.navigation.pop_to_tag("map")
    window.filters.open_page()


def _show_categories(window, *names):
    known = {
        name: group for group in window.venue.categories for name in (group.slug, str(group.id))
    }
    found = list(dict.fromkeys(known[name] for name in names if name in known))
    if any(name not in known for name in names):
        window.toast("This category is not on the map")
    window.filters.choose(found)


def _schedule(window, name):
    """Of the event, or of the place `name`."""
    if not window.agenda.available:
        window.toast("This map has no schedule")
        return
    place = _place(window, name) if name else None
    if name and place is None:
        return
    window.navigation.pop_to_tag("map")
    if place is not None:
        window.places.choose(place)
    window.agenda.open_page(place)


def _show_route(window, start, goal):
    ends = _place(window, start), _place(window, goal)
    if all(ends):
        window.routes.ask(*ends)


def _show_steps(window):
    window.routes.show_steps_soon()


def _locate(window):
    window.navigation.pop_to_tag("map")
    window.positioning.locate()


def _preferences(window):
    window.activate_action("win.preferences")


def _place(window, name):
    """`name`: the last part of a place's web address, or its number."""
    place = window.venue.find(name)
    if place is None:
        window.toast("This place is not on the map")
    return place
