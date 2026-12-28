"""All steps of a route as a list to read."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from semita.ui import icons  # noqa: E402
from semita.ui.widgets import icon_button  # noqa: E402
from semita.venue.itinerary import distance_text  # noqa: E402


class StepsPage(Adw.NavigationPage):
    """`chosen(number)` runs when a step is tapped, counted from 0."""

    def __init__(self, itinerary, venue, current, chosen):
        super().__init__(title="Steps")
        route = itinerary.route
        ends = f"{route.origin.title} → {route.destination.title}"
        steps = Adw.PreferencesGroup(
            title=GLib.markup_escape_text(f"{route.duration_text} · {route.distance_text}"),
            description=GLib.markup_escape_text(ends),
        )
        for number, step in enumerate(itinerary.steps):
            level = venue.level(step.level)
            where = [distance_text(step.distance)] if step.distance else []
            where += [level.title] if level else []
            row = Adw.ActionRow(
                title=step.text,
                subtitle=" · ".join(where),
                use_markup=False,
                activatable=True,
            )
            row.add_prefix(
                Gtk.Image(
                    icon_name=icons.for_step(step.icon),
                    accessible_role=Gtk.AccessibleRole.PRESENTATION,
                )
            )
            if number == current:
                here = Gtk.Image(icon_name="object-select-symbolic", css_classes=["accent"])
                here.update_property([Gtk.AccessibleProperty.LABEL], ["Current Step"])
                row.add_suffix(here)
            row.connect("activated", lambda _row, number: chosen(number), number)
            steps.add(row)
        page = Adw.PreferencesPage()
        page.add(steps)
        header = Adw.HeaderBar()
        header.pack_end(icon_button("edit-copy-symbolic", "Copy Link", "win.copy-route-link"))
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(header)
        self.set_child(view)
