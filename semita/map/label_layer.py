"""Draws the names of places so that they can be read on any tile."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Pango", "1.0")
from gi.repository import Graphene, Gtk, Pango  # noqa: E402

from semita.map import label_choice  # noqa: E402

# A new choice only after this change of zoom; pinching stays smooth.
ZOOM_STEP = 0.1
# Long names are wrapped at this width, or at so many letters of their size.
WRAP_PX, WRAP_LETTERS = 110, 6
# The halo: the text once more in the background's colour around itself.
HALO = [(x * 1.5, y * 1.5) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y]


class LabelLayer:
    def __init__(self, widget):
        self._widget = widget.weak_ref()  # which holds this object
        self._labels = {}  # level → sorted labels
        self._drawn = {}  # label → (render node, width, height)
        self._colours = None
        self._choice = None  # (level, zoom, taken, labels)

    def set_labels(self, labels):
        self._labels = {}
        for label in label_choice.in_order(label for label in labels if label.text.strip()):
            self._labels.setdefault(label.level, []).append(label)
        self._drawn.clear()
        self._choice = None

    def draw(self, snapshot, view, level, palette, taken):
        colours = palette.text.to_string(), palette.halo.to_string()
        if colours != self._colours:
            self._colours = colours
            self._drawn.clear()
        for label in self._chosen(view, level, taken, palette):
            node, width, height = self._node(label, palette)
            x, y = view.to_widget(label.x, label.y)
            x, y = x - width / 2, y - height / 2
            if -width < x < view.width and -height < y < view.height:
                snapshot.save()
                snapshot.translate(Graphene.Point().init(round(x), round(y)))
                snapshot.append_node(node)
                snapshot.restore()

    def _chosen(self, view, level, taken, palette):
        old = self._choice
        if not old or old[0] != level or old[2] != taken or abs(old[1] - view.zoom) >= ZOOM_STEP:
            chosen = label_choice.choose(
                self._labels.get(level, ()),
                view.zoom,
                lambda label: self._node(label, palette)[1:],
                taken,
            )
            self._choice = (level, view.zoom, taken, chosen)
        return self._choice[3]

    def _node(self, label, palette):
        if label not in self._drawn:
            layout = self._widget().create_pango_layout(label.text)
            font = Pango.FontDescription()
            # CSS pixels as points, so that the system's text size applies.
            font.set_size(round(label.font_size * 0.75 * Pango.SCALE))
            font.set_weight(Pango.Weight.SEMIBOLD)
            layout.set_font_description(font)
            layout.set_alignment(Pango.Alignment.CENTER)
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
            layout.set_width(round(max(WRAP_PX, WRAP_LETTERS * label.font_size) * Pango.SCALE))
            _, extents = layout.get_pixel_extents()
            snapshot = Gtk.Snapshot()
            for x, y in HALO:
                _text(snapshot, layout, palette.halo, x - extents.x, y)
            _text(snapshot, layout, palette.text, -extents.x, 0)
            self._drawn[label] = (snapshot.to_node(), extents.width, extents.height)
        return self._drawn[label]


def _text(snapshot, layout, colour, x, y):
    snapshot.save()
    snapshot.translate(Graphene.Point().init(x, y))
    snapshot.append_layout(layout, colour)
    snapshot.restore()
