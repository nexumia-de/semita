"""The route below the map: what it takes and the step to walk now."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from semita.ui import icons  # noqa: E402
from semita.ui.widgets import icon_button, text  # noqa: E402
from semita.venue.itinerary import distance_text  # noqa: E402

FLAT = {"css_classes": ["flat"]}


class RouteCard(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._summary = text("heading")
        self._goal = text("caption", "dim-label")
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        words.append(self._summary)
        words.append(self._goal)
        content = Gtk.Box(spacing=12)
        content.append(words)
        content.append(Gtk.Image(icon_name="view-list-symbolic", css_classes=["dim-label"]))
        top = Gtk.Box(spacing=6)
        top.append(
            Gtk.Button(
                child=content,
                hexpand=True,
                tooltip_text="All Steps",
                action_name="win.route-steps",
                css_classes=["flat"],
            )
        )
        top.append(icon_button("document-edit-symbolic", "Change Route", "win.route", **FLAT))
        top.append(icon_button("window-close-symbolic", "End Route", "win.end-route", **FLAT))
        self.append(top)
        self.append(self._steps())

    def _steps(self):
        self._icon = Gtk.Image(accessible_role=Gtk.AccessibleRole.PRESENTATION)
        self._text = text("body", lines=2)
        self._place = text("caption", "dim-label")
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        words.append(self._text)
        words.append(self._place)
        content = Gtk.Box(spacing=12)
        content.append(self._icon)
        content.append(words)
        box = Gtk.Box(spacing=6)
        box.append(icon_button("go-previous-symbolic", "Previous Step", "win.previous-step"))
        box.append(
            Gtk.Button(
                child=content,
                hexpand=True,
                tooltip_text="Show Step on Map",
                action_name="win.show-step",
                css_classes=["flat", "semita-step"],
            )
        )
        box.append(icon_button("go-next-symbolic", "Next Step", "win.next-step"))
        self._stepper = box
        return box

    def show_route(self, itinerary):
        route = itinerary.route
        self._summary.set_label(f"{route.duration_text} · {route.distance_text}")
        self._goal.set_label(f"To {route.destination.title}")
        self._stepper.set_visible(bool(itinerary.steps))

    def show_step(self, itinerary, number):
        """`number` counts from 0."""
        step = itinerary.steps[number]
        self._icon.set_from_icon_name(icons.for_step(step.icon))
        self._text.set_label(step.text)
        count = f"Step {number + 1} of {len(itinerary.steps)}"
        far = f" · {distance_text(step.distance)}" if step.distance else ""
        self._place.set_label(count + far)
