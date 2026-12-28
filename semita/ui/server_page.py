"""Which server's map the app shows."""

from functools import partial

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402
from phosh_toolkit import closing, tasks  # noqa: E402
from phosh_toolkit import widgets as toolkit  # noqa: E402

from semita.api import DEFAULT_ADDRESS, address  # noqa: E402
from semita.venue.server_check import checked_client  # noqa: E402

# Suggestions; any other address can be typed. The newest event first.
KNOWN = (("40C3", DEFAULT_ADDRESS), ("39C3", "https://39c3.c3nav.de"))


class ServerPage(Adw.NavigationPage):
    """`current` is the address shown now; `changed(client)` runs with the
    Client of another one that has answered."""

    def __init__(self, current, changed):
        super().__init__(title="Map Server")
        self._current = current
        self._changed = changed
        self._asked = None
        # Going back takes the choice back.
        self.connect("hidden", self._forget)
        self._banner = Adw.Banner()
        events = Adw.PreferencesGroup(title="Events")
        self._rows = []
        for name, known in KNOWN:
            row = Adw.ActionRow(
                title=name, subtitle=address.host(known), activatable=True, use_markup=False
            )
            if known == current:
                here = Gtk.Image(icon_name="object-select-symbolic", css_classes=["accent"])
                here.update_property([Gtk.AccessibleProperty.LABEL], ["Shown Now"])
                row.add_suffix(here)
            row.connect("activated", lambda _row, known: self._check(known), known)
            events.add(row)
            self._rows.append(row)
        other = Adw.PreferencesGroup(
            title="Other Server",
            description="Works with every server that runs c3nav",
        )
        self.entry = Adw.EntryRow(title="Address", show_apply_button=True)
        if current not in [known for _, known in KNOWN]:
            self.entry.set_text(current)
        self.entry.connect("apply", lambda row: self._check(row.get_text()))
        other.add(self.entry)
        self._rows.append(self.entry)
        self._busy = toolkit.spinner()
        self._busy.set_visible(False)
        wait = Adw.PreferencesGroup()
        wait.add(self._busy)
        page = Adw.PreferencesPage()
        for group in (events, other, wait):
            page.add(group)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        view.add_top_bar(self._banner)
        self.set_child(view)

    def _check(self, text):
        if text == self._current:
            self.activate_action("navigation.pop")
            return
        self._asked = asked = object()
        self._banner.set_revealed(False)
        self._set_busy(True)
        tasks.run(checked_client, partial(self._answered, asked), text)

    def _forget(self, *_):
        self._asked = None

    def _answered(self, asked, client, error):
        if asked is not self._asked or closing.closed(self):
            return
        self._set_busy(False)
        if error is not None:
            expected = getattr(error, "kind", None) == "no-server"
            self._banner.set_title(str(error) if expected else "Something went wrong")
            self._banner.set_revealed(True)
        else:
            self._changed(client)

    def _set_busy(self, busy):
        self._busy.set_visible(busy)
        for row in self._rows:
            row.set_sensitive(not busy)
