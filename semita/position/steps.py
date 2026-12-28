"""Asynchronous D-Bus calls written as one sequence of steps.

A generator yields a step and gets its result; a step is a function
`start(resume, cancellable)` that calls `resume(result)` once, later or
at once. Everything stays on the main loop, nothing blocks."""

from gi.repository import Gio, GLib

PROPERTIES = "org.freedesktop.DBus.Properties"
CALL_TIMEOUT = 5000  # ms


class Run:
    """Runs `generator`, then `done(value, error)` with what it returned
    or the exception it raised."""

    def __init__(self, generator, done):
        self._generator = generator
        self._done = done
        self._cancellable = Gio.Cancellable()
        self._next(None)

    def cancel(self):
        """Stop; `done` is not called. The generator's `finally` runs."""
        self._done = None
        self._cancellable.cancel()
        self._generator.close()

    def _next(self, result):
        if self._done is None:
            return
        try:
            start = self._generator.send(result)
        except StopIteration as stop:
            self._finish(stop.value, None)
        except Exception as error:
            self._finish(None, error)
        else:
            start(self._next, self._cancellable)

    def _finish(self, value, error):
        done, self._done = self._done, None
        done(value, error)


def call(bus, name, path, interface, method, arguments=None):
    """The step for a method call: its unpacked results as a tuple, or
    the GLib.Error. Does not start a service that is not running."""

    def start(resume, cancellable):
        def answered(connection, result):
            try:
                value = connection.call_finish(result).unpack()
            except GLib.Error as error:
                value = error
            resume(value)

        bus.call(
            name,
            path,
            interface,
            method,
            arguments,
            None,
            Gio.DBusCallFlags.NO_AUTO_START,
            CALL_TIMEOUT,
            cancellable,
            answered,
        )

    return start


def together(steps):
    """All `steps` at the same time; the list of their results."""
    steps = list(steps)

    def start(resume, cancellable):
        results = [None] * len(steps)
        missing = set(range(len(steps)))

        def one(index, result):
            results[index] = result
            missing.discard(index)
            if not missing:
                resume(results)

        if not steps:
            resume(results)
        for index, step in enumerate(steps):
            step(lambda result, index=index: one(index, result), cancellable)

    return start


class PropertyChange:
    """Waits until a property changes, from its creation on."""

    def __init__(self, bus, name, path, interface, prop):
        self._bus = bus
        self._property = prop
        self._changed = False
        self._resume = None
        self._timer = 0
        self._subscription = bus.signal_subscribe(
            name,
            PROPERTIES,
            "PropertiesChanged",
            path,
            interface,
            Gio.DBusSignalFlags.NONE,
            self._on_signal,
        )

    def wait(self, seconds):
        """The step: at the change, or after `seconds` without one."""

        def start(resume, _cancellable):
            if self._changed:
                resume(None)
                return
            self._resume = resume
            self._timer = GLib.timeout_add(int(seconds * 1000), self._on_timeout)

        return start

    def close(self):
        self._resume = None
        self._stop_timer()
        self._bus.signal_unsubscribe(self._subscription)

    def _on_signal(self, _bus, _sender, _path, _signal_interface, _signal, parameters, *_):
        _interface, changed, _invalidated = parameters.unpack()
        if self._property in changed:
            self._changed = True
            self._stop_timer()
            self._continue()

    def _on_timeout(self):
        self._timer = 0
        self._continue()
        return GLib.SOURCE_REMOVE

    def _continue(self):
        resume, self._resume = self._resume, None
        if resume is not None:
            resume(None)

    def _stop_timer(self):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0


def system_bus(resume, cancellable):
    """The step that gives the connection, or the GLib.Error."""

    def connected(_source, result):
        try:
            bus = Gio.bus_get_finish(result)
        except GLib.Error as error:
            bus = error
        resume(bus)

    Gio.bus_get(Gio.BusType.SYSTEM, cancellable, connected)
