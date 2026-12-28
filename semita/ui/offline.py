"""The offline map of the window's server: one download, which goes on
while its dialog is closed and then says how it ended."""

from semita.offline import Download, Phase, Storage
from semita.ui import texts


class OfflineMap:
    def __init__(self, window):
        self._window = window
        self.storage = self.download = None
        self.watched = False  # the preferences show the download
        self._was = Phase.IDLE

    def open(self, client):
        self.close()
        self.storage = Storage(client)
        self.download = Download(client, self.storage)
        self._was = self.download.phase
        self.download.connect("changed", self._changed)

    def close(self):
        """The server changes or the window closes; start() goes on with
        an unfinished download later."""
        old, self.download = self.download, None
        if old is not None:
            old.cancel()

    def _changed(self, download):
        ended = self._was is Phase.RUNNING and download.phase is not Phase.RUNNING
        self._was = download.phase
        if not ended or self.watched or download is not self.download:
            return
        if download.phase is Phase.FAILED:
            # An unexpected exception has no kind.
            full = getattr(download.error, "kind", None) == "storage"
            self._window.toast(
                texts.problem(download.error) if full else "The offline map is not complete"
            )
        elif download.record.complete:
            self._window.toast("The offline map is ready")
