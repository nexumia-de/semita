"""Moves the view over time: flights, smooth zoom steps and coasting."""

import math

import gi

gi.require_version("Adw", "1")
from gi.repository import Adw  # noqa: E402

FLIGHT_MS, STEP_MS = 600, 200
# After this many seconds a coasting map has 1/e of its speed left.
FRICTION = 0.325
# Slower than this (pixels per second) a released map just stops.
SLOWEST = 60
FASTEST = 5000


class Motion:
    """At most one movement at a time. Holds the map view weakly and uses
    its `set_view(view)` and `limited(zoom)`, the nearest allowed zoom."""

    def __init__(self, map_view):
        self._map = map_view.weak_ref()
        self._animation = None
        self._goal = None  # the zoom a smooth step leads to

    def stop(self):
        if self._animation:
            self._animation.pause()
        self._animation = self._goal = None

    def fly(self, start, end):
        self._run(lambda t: start.towards(end, t), FLIGHT_MS, Adw.Easing.EASE_IN_OUT_CUBIC)

    def zoom_by(self, view, steps, px, py):
        """Around a pixel; quick steps after each other add up."""
        goal = self._map().limited((view.zoom if self._goal is None else self._goal) + steps)
        self._run(
            lambda t: view.zoomed(view.zoom + (goal - view.zoom) * t, px, py),
            STEP_MS,
            Adw.Easing.EASE_OUT_CUBIC,
        )
        self._goal = goal

    def coast(self, view, vx, vy):
        """Goes on after a drag with this speed in pixels per second."""
        speed = math.hypot(vx, vy)
        # Without animations the map would jump instead of coasting.
        if speed < SLOWEST or not Adw.get_enable_animations(self._map()):
            return
        slower = min(1, FASTEST / speed) * FRICTION
        seconds = FRICTION * math.log(speed / 10)

        def at(t):
            way = slower * (1 - math.exp(-t * seconds / FRICTION))
            return view.panned(vx * way, vy * way)

        self._run(at, round(seconds * 1000), Adw.Easing.LINEAR)

    def _run(self, view_at, duration, easing):
        self.stop()
        ref = self._map

        def show(t):
            if (map_view := ref()) is not None:
                map_view.set_view(view_at(t))

        target = Adw.CallbackAnimationTarget.new(show)
        animation = Adw.TimedAnimation.new(ref(), 0, 1, duration, target)
        animation.set_easing(easing)
        animation.connect("done", self._done)
        self._animation = animation
        animation.play()

    def _done(self, animation):
        if animation is self._animation:
            self._animation = self._goal = None
