"""A row of a list whose content can move aside for an icon."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Graphene", "1.0")
from gi.repository import Adw, Graphene, Gtk  # noqa: E402
from phosh_toolkit.widgets import unparent_children_on_destroy, weakly  # noqa: E402

BACK_MS = 200


class SlidingRow(Gtk.ListBoxRow):
    """`slide()` moves the content to the left, and an icon follows it into
    the row; `slide_back()` lets it return.

    Both are only drawn elsewhere, not laid out: the list keeps its size
    and its place, and a finger that moves costs no layout. The icon exists
    only meanwhile."""

    ROOM = 72  # pixels: the width of the icon, and the content goes no further

    def __init__(self, **properties):
        super().__init__(**properties)
        self.add_css_class("semita-sliding")
        self._icon = None
        self._distance = 0
        self._animation = None
        unparent_children_on_destroy(self)

    def slide(self, distance, icon_name, strong):
        """By `distance` pixels. `strong`: the icon is on the accent colour."""
        if self._animation is not None:
            self._animation.skip()
        if self._icon is None:
            self._icon = Gtk.Image(
                halign=Gtk.Align.END,
                width_request=self.ROOM,
                can_target=False,
                accessible_role=Gtk.AccessibleRole.PRESENTATION,
                css_classes=["semita-slid"],
            )
            self._icon.set_parent(self)
            # Neither of them is drawn outside of the row.
            self.set_overflow(Gtk.Overflow.HIDDEN)
        self._icon.set_from_icon_name(icon_name)
        if strong:
            self._icon.add_css_class("semita-strong")
        else:
            self._icon.remove_css_class("semita-strong")
        self._move(min(distance, self.ROOM))

    def slide_back(self):
        # The handlers must not keep the row (phosh-toolkit docs/closed-pages.md).
        target = Adw.CallbackAnimationTarget.new(weakly(self._move))
        self._animation = Adw.TimedAnimation.new(self, self._distance, 0, BACK_MS, target)
        self._animation.connect("done", weakly(self._at_rest))
        self._animation.play()

    def _move(self, distance):
        self._distance = distance
        self.queue_draw()

    def _at_rest(self, _animation):
        self._animation = None
        self._icon.unparent()
        self._icon = None
        self.set_overflow(Gtk.Overflow.VISIBLE)

    def do_snapshot(self, snapshot):
        if self._icon is None:
            Gtk.ListBoxRow.do_snapshot(self, snapshot)
            return
        left = 1 if self.get_direction() == Gtk.TextDirection.RTL else -1
        snapshot.translate(Graphene.Point().init(left * self._distance, 0))
        self.snapshot_child(self.get_child(), snapshot)
        # Laid out at the end of the row; its place is behind it.
        snapshot.translate(Graphene.Point().init(-left * self.ROOM, 0))
        self.snapshot_child(self._icon, snapshot)
