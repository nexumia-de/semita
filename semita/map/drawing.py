"""Small helpers to draw in map metres on a Gtk.Snapshot."""

from typing import NamedTuple

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Graphene, Gsk  # noqa: E402


class Palette(NamedTuple):
    """Colours from the style sheet (.semita-map-… in style.css)."""

    accent: Gdk.RGBA
    on_accent: Gdk.RGBA
    text: Gdk.RGBA
    halo: Gdk.RGBA


def rect(x, y, width, height):
    return Graphene.Rect().init(x, y, width, height)


def faded(colour, alpha):
    colour = colour.copy()
    colour.alpha *= alpha
    return colour


def circle(x, y, radius):
    builder = Gsk.PathBuilder()
    builder.add_circle(Graphene.Point().init(x, y), radius)
    return builder.to_path()


def path(view, lines, closed=False):
    """One path of several lines of (x, y) in metres."""
    builder = Gsk.PathBuilder()
    for line in lines:
        for index, point in enumerate(line):
            (builder.line_to if index else builder.move_to)(*view.to_widget(*point))
        if closed:
            builder.close()
    return builder.to_path()


def stroke(width, dash=None, offset=0):
    result = Gsk.Stroke.new(width)
    result.set_line_cap(Gsk.LineCap.ROUND)
    result.set_line_join(Gsk.LineJoin.ROUND)
    if dash:
        result.set_dash(dash)
        result.set_dash_offset(offset)
    return result
