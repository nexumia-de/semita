"""The user's position on the map: asking for consent, the dot, following
it, and what to say when there is none."""

from dataclasses import replace

import gi

gi.require_version("Adw", "1")
from gi.repository import Adw  # noqa: E402

from semita.development import is_played, server_name  # noqa: E402
from semita.development import locator as make_locator  # noqa: E402
from semita.map import Position  # noqa: E402
from semita.position import State  # noqa: E402
from semita.ui import texts  # noqa: E402
from semita.ui.locate_button import LocateButton  # noqa: E402
from semita.ui.view_privacy import OwnPlace  # noqa: E402

# The locate button does not leave the map further out than this.
NEAR = 2


def sent_text(server):
    """What leaves the device, for the question and the preferences."""
    return (
        "While the map is on the screen, the app sends what it hears of the event’s Wi-Fi "
        f"access points to {server_name(server)}: their addresses, names, frequencies and "
        "signal strengths, and how old each value is. Other networks are never sent, and the "
        "app stores no positions."
    )


class Positioning:
    """`window` as for places.Places. One Locator per server; nothing is
    scanned before the user said yes for that server."""

    def __init__(self, window):
        self._window = window
        self.locator = None
        self._played = None  # the demo's switch, never saved; None: a real server
        self._question = None  # the open dialog
        self.following = False
        self.own_place = OwnPlace()
        self._explain = False  # the user waits for an answer to a tap
        self._come_near = False  # the next way there may zoom in
        self.button = LocateButton()
        window.map_page.corner.append(self.button)

    @property
    def place(self):
        """The position as an end of a route, or None."""
        fix = self.locator.fix if self.locator else None
        if fix is None:
            return None
        found = fix.location
        return replace(found, title="My Position", subtitle=found.title, icon="my_location")

    # The server and the map

    def open(self, client):
        self.close()
        if self._question is not None:
            # It was about another server.
            self._question.force_close()
            self._question = None
        self._played = True if is_played(client.server) else None
        self.own_place = OwnPlace()
        self.locator = make_locator(client)
        self.locator.connect("state-changed", self._state_changed)
        self.locator.connect("fix-changed", self._fix_changed)
        self.update_visible()
        self._update_button()
        if self.allowed:
            self.locator.start()

    def close(self):
        """The server changes or the window closes."""
        self.following = self._explain = False
        if self.locator is not None:
            self.locator.stop()

    def follow_map(self, map_view):
        map_view.connect("moved", self._moved)
        self._show_fix()

    def update_visible(self):
        """Nothing is scanned while nobody sees the map."""
        if self.locator is not None:
            window = self._window
            shown = window.navigation.get_visible_page() is window.map_page
            self.locator.set_visible(shown and not window.is_suspended())

    # Consent

    @property
    def allowed(self):
        return self._window.state.locating if self._played is None else self._played

    @allowed.setter
    def allowed(self, value):
        if self._played is None:
            self._window.state.locating = value
        else:
            self._played = value
        if value:
            self.locator.start()
        else:
            self.following = False
            self.locator.stop()

    def _ask(self):
        if self._question is not None:
            return
        window = self._window
        self._question = dialog = Adw.AlertDialog(
            heading="Show Your Position?",
            body=f"{sent_text(window.client.server)}\n\nYou can turn this off in the preferences.",
        )
        dialog.add_response("cancel", "Not Now")
        dialog.add_response("allow", "Show Position")
        dialog.set_response_appearance("allow", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("allow")
        dialog.set_close_response("cancel")
        client = window.client

        def answered(dialog, response):
            if dialog is self._question:
                self._question = None
            if response == "allow" and client is window.client:
                self.allowed = True
                self.locate()

        dialog.connect("response", answered)
        dialog.present(window)

    # The button

    def locate(self, *_):
        """Go to the position and follow it; ask or explain first if
        there is none."""
        if not self.allowed:
            self._ask()
            return
        self.following = self._come_near = True
        fix = self.locator.fix
        reason = texts.no_position(self.locator)
        self._explain = fix is None and reason is None
        if fix is not None:
            self._go()
        elif reason:
            self._window.toast(reason)
        self._update_button()
        self.locator.refresh()

    def _moved(self, _map):
        if self.following:
            self.following = False
            self._update_button()

    def _go(self):
        position = self._position()
        zoom = max(NEAR, self._window.map.view.zoom) if self._come_near else None
        self._come_near = False
        self.own_place.follow(position.x, position.y)
        self._window.map.follow(position.x, position.y, position.level, zoom)

    # What the locator tells

    def _state_changed(self, locator):
        self._update_button()
        reason = texts.no_position(locator)
        if locator.state is State.LOCATED:
            self._explain = False
        elif reason and self._explain:
            self._explain = False
            self._window.toast(reason)

    def _fix_changed(self, locator):
        if (fix := locator.fix) is not None:
            shown = self._window.map
            self.own_place.found(fix.x, fix.y, shown.view if shown else None)
        self._show_fix()
        if self.following and locator.fix is not None and self._window.map:
            self._go()

    def _position(self):
        """The fix as the map shows it, or None."""
        fix, venue = self.locator.fix, self._window.venue
        if fix is None or venue is None:
            return None
        return Position(venue.main_level(fix.level), fix.x, fix.y, fix.precision or 0)

    def _show_fix(self):
        if self._window.map:
            self._window.map.set_position(self._position())

    def _update_button(self):
        self.button.show_state(self.locator, self.following)
