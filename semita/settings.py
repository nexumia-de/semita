"""What the user set for the whole app; what belongs to one server is in
venue/state.py."""

import logging
from dataclasses import dataclass

from phosh_toolkit.route import AddressError
from phosh_toolkit.settings import JsonStore, app_dir

from semita.api import DEFAULT_ADDRESS, address

log = logging.getLogger(__name__)


@dataclass
class Settings:
    style: str = "system"  # of phosh_toolkit.style
    server: str = ""  # empty: the default, also when a release changes it


class SettingsFile:
    """The Settings on disk, saved with each change."""

    def __init__(self):
        self._store = JsonStore(app_dir("config", "semita") / "settings.json", Settings)
        try:
            self._settings = self._store.load()
        except OSError as error:
            log.warning("cannot read the settings: %s", error)
            self._settings = Settings()

    def _save(self):
        try:
            self._store.save(self._settings)
        except OSError as error:
            log.warning("cannot save the settings: %s", error)

    @property
    def style(self):
        return self._settings.style

    @style.setter
    def style(self, value):
        self._settings.style = value
        self._save()

    @property
    def server(self):
        """The server's address; the default if the kept one is none."""
        kept = self._settings.server
        try:
            return address.clean(kept) if kept and isinstance(kept, str) else DEFAULT_ADDRESS
        except AddressError:
            return DEFAULT_ADDRESS

    @server.setter
    def server(self, value):
        self._settings.server = "" if value == DEFAULT_ADDRESS else value
        self._save()
