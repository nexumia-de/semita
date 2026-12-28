"""Actions of the application that open a state of the app from outside:
`gapplication action`, keyboard shortcuts and the release screenshots.
Actions of a window are not on D-Bus, those of the application are."""

from gi.repository import Gio, GLib


def install(app):
    """Adds the actions of docs/commands.md to `app`."""
    for name, kind, call in (
        ("search", "s", _search),
        ("show-place", "s", _show_place),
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
