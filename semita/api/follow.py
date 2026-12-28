"""Show the copy on disk at once, then what the server says."""

from phosh_toolkit import tasks


def follow(call, shown):
    """Run `call` of a Client twice on workers: with `stored=True`, then
    asking the server. `shown(value, error, final)` runs on the main loop,

    - first with the copy on disk, `final` False; left out without a copy;
    - then `final` True, with the server's answer, or the copy again when
      the server did not answer (`client.online` tells). It is the same
      object as before when nothing changed. `error` is set (and `value` None)
      only when there is nothing to show or the server refused.

    follow(client.levels, self._on_levels)"""

    def ask(old):
        new = call()
        return old if new == old else new

    def on_stored(value, _error):
        if value is not None:
            shown(value, None, False)
        tasks.run(ask, lambda new, error: shown(new, error, True), value)

    tasks.run(lambda: call(stored=True), on_stored)
