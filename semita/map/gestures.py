"""Touch, pointer, wheel and keyboard on the map view."""

from collections import deque

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

# Milliseconds a tap waits for the second one of a double tap.
DOUBLE_TAP_MS = 250
# Milliseconds of a drag that give its speed when the finger is lifted.
SPEED_MS = 80
WHEEL_STEP = 0.5
# Zoom per pixel of a touchpad scroll with Ctrl.
TOUCHPAD_STEP = 0.01
KEY_PAN = 80
PAN_KEYS = {
    Gdk.KEY_Left: (1, 0),
    Gdk.KEY_Right: (-1, 0),
    Gdk.KEY_Up: (0, 1),
    Gdk.KEY_Down: (0, -1),
    Gdk.KEY_KP_Left: (1, 0),
    Gdk.KEY_KP_Right: (-1, 0),
    Gdk.KEY_KP_Up: (0, 1),
    Gdk.KEY_KP_Down: (0, -1),
}
ZOOM_KEYS = {
    Gdk.KEY_plus: 1,
    Gdk.KEY_equal: 1,
    Gdk.KEY_KP_Add: 1,
    Gdk.KEY_minus: -1,
    Gdk.KEY_KP_Subtract: -1,
}


class Gestures:
    """Turns input into calls of the map view: `view`, `set_view(view)`,
    `limited(zoom)`, `motion`, `tapped_at(px, py)`, `pressed_long_at(px, py)`
    and the signal "moved".
    Holds the map weakly: the map's controllers hold this object."""

    def __init__(self, map_view):
        self._map_ref = map_view.weak_ref()
        self._moved = None  # offset of the drag already applied
        self._is_tap = False  # until the finger moves or a second one comes
        self._track = deque()  # (ms, x, y) of the running drag
        self._pinch_start = None  # (map x, map y, zoom)
        self._tap = 0  # timeout of a tap that may become a double tap
        self._pointer = None
        self._drag = Gtk.GestureDrag()
        self._drag.connect("drag-begin", self._drag_begin)
        self._drag.connect("drag-update", self._drag_update)
        self._drag.connect("drag-end", self._drag_end)
        self._drag.connect("cancel", lambda *_: self._track.clear())
        self._pinch = Gtk.GestureZoom()
        self._pinch.connect("begin", self._pinch_begin)
        self._pinch.connect("scale-changed", self._pinch_changed)
        self._pinch.connect("end", self._pinch_end)
        self._pinch.connect("cancel", self._pinch_end)
        click = Gtk.GestureClick()
        click.connect("pressed", self._pressed)
        click.connect("released", self._released)
        press = Gtk.GestureLongPress()
        press.connect("pressed", self._pressed_long)
        # The same for a mouse, which nobody holds down for long.
        secondary = Gtk.GestureClick(button=Gdk.BUTTON_SECONDARY)
        secondary.connect("pressed", lambda _g, _n, x, y: self._map.pressed_long_at(x, y))
        scroll = Gtk.EventControllerScroll(
            flags=Gtk.EventControllerScrollFlags.BOTH_AXES | Gtk.EventControllerScrollFlags.KINETIC
        )
        scroll.connect("scroll", self._scroll)
        scroll.connect("decelerate", self._decelerate)
        pointer = Gtk.EventControllerMotion()
        pointer.connect("enter", self._pointer_at)
        pointer.connect("motion", self._pointer_at)
        pointer.connect("leave", lambda *_: self._pointer_at(None))
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        for controller in (self._drag, self._pinch, click, press, secondary, scroll, pointer, keys):
            map_view.add_controller(controller)

    @property
    def _map(self):
        return self._map_ref()

    # Drag. It never claims the finger: GTK would then keep it from the
    # pinch when the second finger comes a moment later (docs/map-widget.md).

    def _drag_begin(self, *_):
        self._map.motion.stop()
        self._moved = None
        self._track.clear()

    def _drag_update(self, gesture, x, y):
        if self._pinch_start:
            self._moved = (x, y)
            return
        if self._moved is None:
            start = gesture.get_start_point()
            if not self._map.drag_check_threshold(
                int(start.x), int(start.y), int(start.x + x), int(start.y + y)
            ):
                return
            self._is_tap = False
            self._moved = (x, y)
            self._map.emit("moved")
        dx, dy = x - self._moved[0], y - self._moved[1]
        self._moved = (x, y)
        self._track.append((gesture.get_current_event_time(), x, y))
        while self._track[-1][0] - self._track[0][0] > SPEED_MS:
            self._track.popleft()
        self._map.set_view(self._map.view.panned(dx, dy))

    def _drag_end(self, gesture, _x, _y):
        vx, vy = speed(self._track, gesture.get_current_event_time())
        self._track.clear()
        if not self._pinch_start:
            self._map.motion.coast(self._map.view, vx, vy)

    # Pinch

    def _pinch_begin(self, gesture, _sequence):
        found, x, y = gesture.get_bounding_box_center()
        if not found:
            return
        self._is_tap = False
        self._map.motion.stop()
        self._track.clear()
        view = self._map.view
        self._pinch_start = (*view.to_map(x, y), view.zoom)

    def _pinch_changed(self, gesture, factor):
        found, x, y = gesture.get_bounding_box_center()
        if found and self._pinch_start and factor > 0:
            self._map.pinched(*self._pinch_start, factor, x, y)

    def _pinch_end(self, *_):
        self._pinch_start = None

    # Taps

    def _pressed(self, *_):
        self._is_tap = True

    def _released(self, _gesture, presses, x, y):
        if not self._is_tap:
            return
        self._map.grab_focus()
        self._forget_tap()
        if presses == 1:
            self._tap = GLib.timeout_add(DOUBLE_TAP_MS, self._single_tap, x, y)
        elif presses % 2 == 0:
            self._map.motion.zoom_by(self._map.view, 1, x, y)

    def _single_tap(self, x, y):
        self._tap = 0
        if self._map is not None:  # freed since
            self._map.tapped_at(x, y)
        return GLib.SOURCE_REMOVE

    def _forget_tap(self):
        if self._tap:
            GLib.source_remove(self._tap)
            self._tap = 0

    def _pressed_long(self, gesture, x, y):
        if not self._is_tap:
            return
        self._is_tap = False
        gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        self._map.pressed_long_at(x, y)

    # Wheel, touchpad, keyboard

    def _pointer_at(self, _controller, x=None, y=None):
        self._pointer = None if x is None else (x, y)

    def _anchor(self):
        view = self._map.view
        return self._pointer or (view.width / 2, view.height / 2)

    def _scroll(self, controller, dx, dy):
        control = controller.get_current_event_state() & Gdk.ModifierType.CONTROL_MASK
        if controller.get_unit() == Gdk.ScrollUnit.WHEEL:
            self._map.motion.zoom_by(self._map.view, -dy * WHEEL_STEP, *self._anchor())
        elif control:
            view = self._map.view
            zoom = self._map.limited(view.zoom - dy * TOUCHPAD_STEP)
            self._map.motion.stop()
            self._map.set_view(view.zoomed(zoom, *self._anchor()))
        else:
            self._map.motion.stop()
            self._map.emit("moved")
            self._map.set_view(self._map.view.panned(-dx, -dy))
        return Gdk.EVENT_STOP

    def _decelerate(self, controller, vx, vy):
        control = controller.get_current_event_state() & Gdk.ModifierType.CONTROL_MASK
        if controller.get_unit() != Gdk.ScrollUnit.WHEEL and not control:
            self._map.motion.coast(self._map.view, -vx, -vy)

    def _key(self, _controller, key, _code, state):
        if state & Gdk.ModifierType.ALT_MASK:  # Alt+arrow is navigation
            return Gdk.EVENT_PROPAGATE
        view = self._map.view
        if key in ZOOM_KEYS:
            self._map.motion.zoom_by(view, ZOOM_KEYS[key], view.width / 2, view.height / 2)
        elif key in PAN_KEYS:
            self._map.motion.stop()
            x, y = PAN_KEYS[key]
            self._map.emit("moved")
            self._map.set_view(view.panned(x * KEY_PAN, y * KEY_PAN))
        else:
            return Gdk.EVENT_PROPAGATE
        return Gdk.EVENT_STOP


def speed(track, now):
    """Pixels per second at the end of a drag; none after a rest."""
    if len(track) < 2 or now - track[-1][0] > SPEED_MS:
        return 0, 0
    (t0, x0, y0), (t1, x1, y1) = track[0], track[-1]
    seconds = max(t1 - t0, 1) / 1000
    return (x1 - x0) / seconds, (y1 - y0) / seconds
