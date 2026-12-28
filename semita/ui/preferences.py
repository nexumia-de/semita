"""The preferences: position, offline map, routes, venue and style."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402
from phosh_toolkit import closing  # noqa: E402
from phosh_toolkit.style import style_row  # noqa: E402

from semita.development import server_name  # noqa: E402
from semita.ui.offline_group import OfflineGroup  # noqa: E402
from semita.ui.positioning import sent_text  # noqa: E402
from semita.ui.server_page import ServerPage  # noqa: E402


class PreferencesDialog(Adw.PreferencesDialog):
    """`window` is the Window whose venue the settings are about."""

    def __init__(self, window):
        super().__init__(search_enabled=False)
        self._window = window
        self.page = Adw.PreferencesPage()
        for group in (
            self._position(),
            self._offline(),
            self._venue(),
            self._appearance(),
        ):
            self.page.add(group)
        self.add(self.page)

    def _position(self):
        positioning = self._window.positioning
        group = Adw.PreferencesGroup(
            title="Position", description=sent_text(self._window.client.server)
        )
        self.position_row = Adw.SwitchRow(title="Show My Position", active=positioning.allowed)

        def switched(row, _property):
            if row.get_active() != positioning.allowed:
                positioning.allowed = row.get_active()

        self.position_row.connect("notify::active", switched)
        group.add(self.position_row)
        return group

    def _offline(self):
        self.offline = OfflineGroup(self._window, self.add_toast)
        self.connect("closed", lambda *_: self.offline.close())
        return self.offline

    def _venue(self):
        group = Adw.PreferencesGroup(title="Venue")
        self.server_row = _page_row("Map Server", server_name(self._window.client.server))
        self.server_row.connect("activated", self._open_server)
        group.add(self.server_row)
        self.options_row = _page_row("Route Options", "")
        self.options_row.connect("activated", self._open_options)
        self._show_options()
        group.add(self.options_row)
        return group

    def _show_options(self, *_):
        choices = self._window.routes.choices
        self.options_row.set_sensitive(choices.available)
        self.options_row.set_subtitle(choices.text)

    def _open_options(self, _row):
        def ready(page):
            if not closing.closed(self):
                page.connect("hidden", self._show_options)
                self.push_subpage(page)

        self._window.routes.choices.make_page(ready)

    def _open_server(self, _row):
        self.push_subpage(ServerPage(self._window.client.server, self._server_changed))

    def _server_changed(self, client):
        window = self._window
        window.get_application().settings.server = client.server
        self.close()
        window.open(client)

    def _appearance(self):
        settings = self._window.get_application().settings
        group = Adw.PreferencesGroup(title="Appearance")
        self.style_row = style_row(settings.style, lambda style: setattr(settings, "style", style))
        group.add(self.style_row)
        return group


def _page_row(title, subtitle):
    row = Adw.ActionRow(title=title, subtitle=subtitle, use_markup=False, activatable=True)
    row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
    return row
