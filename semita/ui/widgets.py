"""Small parts that several pages use."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Pango  # noqa: E402

from semita.ui import icons  # noqa: E402

CONTENT_WIDTH = 600


def icon_button(icon_name, label, action_name=None, **properties):
    """A button without text, named for screen readers and the pointer."""
    button = Gtk.Button(
        icon_name=icon_name, tooltip_text=label, valign=Gtk.Align.CENTER, **properties
    )
    button.update_property([Gtk.AccessibleProperty.LABEL], [label])
    if action_name:
        button.set_action_name(action_name)
    return button


def text(*css_classes, lines=1, **properties):
    """A label at the start of its line that never makes the page wider."""
    return Gtk.Label(
        xalign=0,
        hexpand=True,
        wrap=lines > 1,
        wrap_mode=Pango.WrapMode.WORD_CHAR,
        lines=lines,
        ellipsize=Pango.EllipsizeMode.END,
        css_classes=css_classes,
        **properties,
    )


def bar(child):
    """`child` as the content of a bottom bar: not wider than a page's
    content, with buttons that fit a thumb (style.css)."""
    return Adw.Clamp(
        child=child,
        maximum_size=CONTENT_WIDTH,
        margin_top=6,
        margin_bottom=6,
        margin_start=12,
        margin_end=12,
        css_classes=["semita-bar"],
    )


class RouteButtons(Gtk.Box):
    """Both ends of a route for the chosen place (actions.py)."""

    def __init__(self):
        super().__init__(spacing=6, homogeneous=True)
        self.append(Gtk.Button(label="Route From Here", action_name="win.route-from-here"))
        to_here = Gtk.Button(label="Route To Here", action_name="win.route-to-here")
        to_here.add_css_class("suggested-action")
        self.append(to_here)


class PlaceRow(Adw.ActionRow):
    """A place in a list; `place` can change, for lists that are filled
    again and again."""

    def __init__(self, place=None):
        super().__init__(activatable=True, use_markup=False, title_lines=2, subtitle_lines=2)
        self._icon = Gtk.Image(accessible_role=Gtk.AccessibleRole.PRESENTATION)
        self.add_prefix(self._icon)
        self.place = None
        if place is not None:
            self.show_place(place)

    def show_place(self, place):
        if place is self.place:
            return
        self.place = place
        self._icon.set_from_icon_name(icons.for_place(place))
        self.set_title(place.title)
        self.set_subtitle(place.subtitle)
