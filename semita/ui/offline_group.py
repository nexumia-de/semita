"""Downloading the map and deleting what is stored, in the preferences."""

from functools import partial

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402
from phosh_toolkit import tasks  # noqa: E402

from semita.offline import Download, Phase, Plan  # noqa: E402
from semita.ui import texts  # noqa: E402


class OfflineGroup(Adw.PreferencesGroup):
    """`window` has `offline`, `venue` and `map_version`. close() when the
    dialog is closed; the download goes on."""

    def __init__(self, window, add_toast):
        super().__init__(
            title="Offline Map",
            description="Map and search work without network, routes and your position do not",
        )
        self._window = window
        self._add_toast = add_toast
        self._offline = window.offline
        self._offline.watched = True
        self._download = window.offline.download
        self._storage = window.offline.storage
        self._plan = Plan.for_venue(window.venue) if window.venue else None
        self._stored = None  # (bytes of all, (tiles, their bytes)), None: not known yet
        self._undo = None  # the Record of what can still come back
        self._toast = None  # offers it
        self._closed = False
        self.button = Gtk.Button(valign=Gtk.Align.CENTER, height_request=44)
        self.button.connect("clicked", self._pressed)
        self.row = Adw.ActionRow(
            title="Download Map for Offline Use", use_markup=False, subtitle_lines=3
        )
        self.row.add_suffix(self.button)
        self.row.set_activatable_widget(self.button)
        self.add(self.row)
        self.bar = Gtk.ProgressBar(margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        self.bar.update_property([Gtk.AccessibleProperty.LABEL], ["Download"])
        self._bar_row = Adw.PreferencesRow(child=self.bar, activatable=False, title="Download")
        self.add(self._bar_row)
        # Not red: Undo brings everything back.
        self.delete_button = Gtk.Button(label="Delete", valign=Gtk.Align.CENTER, height_request=44)
        self.delete_button.connect("clicked", self._delete)
        self.stored_row = Adw.ActionRow(title="Delete Offline Data", use_markup=False)
        self.stored_row.add_suffix(self.delete_button)
        self.add(self.stored_row)
        self._handler = self._download.connect("changed", self._changed)
        self._was = self._download.phase
        self._show()
        # What an earlier deletion left behind goes first.
        tasks.run(self._look, self._measured, True)

    def close(self):
        self._closed = True
        self._offline.watched = False
        self._download.disconnect(self._handler)
        self._end_undo()

    # What is stored

    def _look(self, tidy=False):
        if tidy:
            self._storage.drop()
        return self._storage.size(), self._storage.tiles()

    def _measure(self):
        tasks.run(self._look, self._measured)

    def _measured(self, stored, _error):
        if not self._closed:
            self._stored = stored or self._stored
            self._show()

    # The rows

    def _changed(self, download):
        if download.phase is not self._was:
            self._was = download.phase
            if download.phase is Phase.FAILED:
                problem = texts.problem(download.error)
                self._add_toast(Adw.Toast(title=problem, use_markup=False))
            self._measure()
        self._show()

    def _show(self):
        record = self._download.record
        running = self._download.phase is Phase.RUNNING
        plan = self._plan
        possible = bool(plan and plan.tiles)
        if running:
            label, text = "Cancel", _progress(record)
        elif plan is None:
            label, text = "Download", "Available once the map is loaded"
        elif not possible:
            label, text = "Download", "This map is too large"
        elif record.partial:
            what = "Update not complete" if record.updates else "Not complete"
            label, text = "Continue", f"{what}, {_progress(record)}"
        elif record.complete:
            label, text = "Update", self._age(record)
        else:
            label, text = "Download", self._estimate(plan)
        self.row.set_subtitle(text)
        self.button.set_label(label)
        self.button.set_sensitive(running or possible)
        self._bar_row.set_visible(running)
        self.bar.set_fraction(record.done / record.total if record.total else 0)
        size = self._stored[0] if self._stored else 0
        self.stored_row.set_subtitle(
            f"{texts.size(size)} stored, with the parts of the map you have seen"
            if size
            else "Nothing stored"
        )
        self.delete_button.set_sensitive(bool(size))

    def _estimate(self, plan):
        count = len(plan.tiles)
        size = texts.size(plan.size(self._stored[1] if self._stored else (0, 0)))
        minutes = Download.minutes(count)
        return f"About {size} in {count} parts, takes about {minutes} min to spare the server"

    def _age(self, record):
        day = GLib.DateTime.new_from_unix_local(int(record.finished)).format("%-d %B %Y")
        if self._window.map_version not in (None, record.version):
            return f"Downloaded on {day}, the map has changed since then"
        return f"Downloaded on {day}"

    # The buttons

    def _pressed(self, _button):
        if self._download.phase is Phase.RUNNING:
            self._download.cancel()
        else:
            self._end_undo()
            self._download.start(self._plan, self._window.venue.settings)

    def _delete(self, _button):
        # set_aside() drops what an earlier deletion left.
        self._undo = record = self._download.record
        self._download.forget()
        tasks.run(self._storage.set_aside, partial(self._deleted, record))

    def _deleted(self, record, _result, _error):
        if self._closed or self._undo is not record:
            tasks.run(self._storage.drop)
            return
        self._measure()
        toast = Adw.Toast(title="Offline data deleted", button_label="Undo")
        toast.connect("button-clicked", self._bring_back, record)
        toast.connect("dismissed", self._dismissed, record)
        self._toast = toast
        self._add_toast(toast)

    def _bring_back(self, _toast, record):
        if self._undo is record:
            self._undo = None
            tasks.run(self._storage.restore, self._restored(record), record)

    def _restored(self, record):
        def done(_result, _error):
            self._download.forget(record)
            if not self._closed:
                self._measure()

        return done

    def _dismissed(self, _toast, record):
        if self._undo is record:
            self._end_undo()

    def _end_undo(self):
        if self._undo is not None:
            self._undo = None
            toast, self._toast = self._toast, None
            if toast is not None:
                toast.dismiss()
            tasks.run(self._storage.drop)


def _progress(record):
    return f"{record.done} of {record.total} parts loaded" if record.total else "Starting…"
