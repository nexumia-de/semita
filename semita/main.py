"""The application: actions, style sheet and start."""

import logging
import os
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, Gtk  # noqa: E402
from phosh_toolkit import feedback, http, style, whats_new  # noqa: E402

from semita import APP_ID, NAME, REPO, USER_AGENT, VERSION_LABEL  # noqa: E402
from semita.about import about_dialog  # noqa: E402
from semita.api import Client  # noqa: E402
from semita.commands import install as install_commands  # noqa: E402
from semita.development import server_address  # noqa: E402
from semita.settings import SettingsFile  # noqa: E402
from semita.window import Window  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
# The release notes of a run from the source tree; the installed app
# reads its installed metainfo.
SOURCE_METAINFO = DATA / "de.nexumia.Semita.metainfo.xml"


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.settings = SettingsFile()
        self._add_action("about", self._on_about)
        self._add_action("quit", lambda *_: self.quit())
        install_commands(self)
        self.set_accels_for_action("app.quit", ["<Control>q"])
        self.set_accels_for_action("win.search", ["<Control>f"])
        self.set_accels_for_action("win.preferences", ["<Control>comma"])
        feedback.install(
            self,
            repo=REPO,
            app_name=NAME,
            version=VERSION_LABEL,
            client=http.Client(USER_AGENT),
        )
        self.whats_new = whats_new.install(self, source=SOURCE_METAINFO)

    def _add_action(self, name, callback):
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", callback)
        self.add_action(action)

    def do_startup(self):
        Adw.Application.do_startup(self)
        style.apply(self.settings.style)
        display = Gdk.Display.get_default()
        css = Gtk.CssProvider()
        css.load_from_path(str(Path(__file__).with_name("style.css")))
        Gtk.StyleContext.add_provider_for_display(
            display, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        # Running from the source tree: the icons are not installed.
        if (DATA / "icons").is_dir():
            Gtk.IconTheme.get_for_display(display).add_search_path(str(DATA / "icons"))

    def do_activate(self):
        window = self.props.active_window or Window(
            self, Client(server_address(self.settings.server))
        )
        window.present()
        self.whats_new.announce(window.add_toast)

    def _on_about(self, *_):
        about_dialog(SOURCE_METAINFO).present(self.props.active_window)


def main(argv):
    logging.basicConfig(format="semita: %(name)s: %(message)s")
    if os.environ.get("SEMITA_DEBUG"):
        logging.getLogger("semita").setLevel(logging.DEBUG)
    return Application().run(argv)
