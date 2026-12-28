"""The preferences used like a person would."""
# ruff: noqa: F811

import threading
import time

import gi
import pytest

gi.require_version("Adw", "1")
from gi.repository import Adw  # noqa: E402

from semita.api import Client  # noqa: E402
from semita.offline import Phase  # noqa: E402
from semita.settings import SettingsFile  # noqa: E402
from semita.ui import server_page  # noqa: E402
from semita.ui.options_page import OptionsPage  # noqa: E402
from semita.ui.server_page import ServerPage  # noqa: E402
from tests import recorded_server  # noqa: E402
from tests.test_ui import inside, server, until, user  # noqa: E402, F401


@pytest.fixture
def dialog(app, user, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setattr(app, "settings", SettingsFile())
    monkeypatch.setattr(user.window.offline.download, "_rest", 0)
    user.ready()
    return open_preferences(user)


def open_preferences(user):
    user.do("preferences")
    dialog = user.window.get_visible_dialog()
    # libadwaita 1.5 cannot close it again before it is open.
    end = time.monotonic() + 0.5
    until(lambda: time.monotonic() > end)
    return dialog


def subpage(dialog, kind):
    until(lambda: inside(dialog, kind))
    return inside(dialog, kind)[0]


def test_the_style_is_applied_and_kept(dialog):
    manager = Adw.StyleManager.get_default()
    dialog.style_row.set_selected(2)
    assert manager.get_color_scheme() == Adw.ColorScheme.FORCE_DARK
    assert SettingsFile().style == "dark"
    dialog.style_row.set_selected(0)
    assert manager.get_color_scheme() == Adw.ColorScheme.DEFAULT


def test_the_switch_is_the_consent(user, dialog, monkeypatch):
    started = []
    locator = user.window.positioning.locator
    monkeypatch.setattr(locator, "start", lambda: started.append(True))
    monkeypatch.setattr(locator, "stop", lambda: started.append(False))
    dialog.position_row.set_active(True)
    assert user.window.state.locating
    dialog.position_row.set_active(False)
    assert not user.window.state.locating and started == [True, False]


def test_another_server_is_checked_and_kept(user, dialog, app):
    dialog.server_row.emit("activated")
    page = subpage(dialog, ServerPage)
    page.entry.set_text("http://127.0.0.1:1")
    page.entry.emit("apply")
    until(page._banner.get_revealed)
    assert "Nothing answers" in page._banner.get_title()
    old = user.window.client
    assert app.settings.server != old.server
    other = recorded_server.serve()
    page.entry.set_text(other.url)
    page.entry.emit("apply")
    until(lambda: user.window.client is not old)
    assert SettingsFile().server == user.window.client.server == other.url
    user.ready()
    other.stop()


def test_the_route_options_after_the_first_route(user, dialog):
    assert not dialog.options_row.get_sensitive()
    dialog.close()
    user.route()
    until(lambda: user.bar == "route")
    dialog = open_preferences(user)
    assert dialog.options_row.get_subtitle() == "Default"
    dialog.options_row.emit("activated")
    page = subpage(dialog, OptionsPage)
    page._rows[0][0].set_selected(1)
    assert user.window.state.options is not None
    page.activate_action("navigation.pop")
    until(lambda: dialog.options_row.get_subtitle() == "Changed")


def test_download_delete_and_undo(user, dialog):
    group = dialog.offline
    until(lambda: group._stored)
    assert group.button.get_label() == "Download" and "MB in" in group.row.get_subtitle()
    group.button.emit("clicked")
    assert group.button.get_label() == "Cancel" and group._bar_row.get_visible()
    until(lambda: user.window.offline.download.record.done > 2)
    group.button.emit("clicked")
    assert group.button.get_label() == "Continue"
    group.button.emit("clicked")
    until(lambda: user.window.offline.download.phase is Phase.IDLE)
    assert group.button.get_label() == "Update"
    record = user.window.offline.download.record
    toasts = []
    group._add_toast = toasts.append
    group.delete_button.emit("clicked")
    until(lambda: toasts)
    assert group.button.get_label() == "Download"
    toasts[0].emit("button-clicked")
    toasts[0].emit("dismissed")
    until(lambda: user.window.offline.download.record is record)
    until(lambda: user.window.offline.storage.tiles()[0] >= record.total)


def test_the_end_is_told_when_the_dialog_is_closed(user, dialog, monkeypatch):
    toasts = []
    monkeypatch.setattr(user.window, "toast", lambda title, *_: toasts.append(title))
    dialog.offline.button.emit("clicked")
    dialog.close()
    until(lambda: toasts)
    assert toasts == ["The offline map is ready"]


def test_a_closed_dialog_lets_go_of_its_content(user, dialog):
    dialog.close()
    until(lambda: not inside(dialog, Adw.SwitchRow))


def test_going_back_during_the_check_keeps_the_server(user, dialog, monkeypatch):
    go, checked = threading.Event(), []

    def slow(_text):
        go.wait(5)
        checked.append(True)
        return Client(user.window.client.server)

    monkeypatch.setattr(server_page, "checked_client", slow)
    dialog.server_row.emit("activated")
    page = subpage(dialog, ServerPage)
    old = user.window.client
    page._check("https://example.org")
    dialog.pop_subpage()
    until(lambda: page._asked is None)
    go.set()
    until(lambda: checked)
    end = time.monotonic() + 0.3
    until(lambda: time.monotonic() > end)
    assert user.window.client is old


def test_a_problem_of_the_download_is_a_toast(user, dialog, monkeypatch):
    group, toasts = dialog.offline, []
    group._add_toast = toasts.append
    monkeypatch.setattr(user.window.client.caches[1], "put", lambda *_: None)
    monkeypatch.setattr(user.window.client, "has_tile", lambda *_: False)
    group.button.emit("clicked")
    until(lambda: toasts)
    assert toasts[0].get_title() == "No room to store the offline map"
    assert group.row.get_subtitle().startswith("Not complete")


def test_a_new_download_ends_the_offer_to_undo(user, dialog):
    group, toasts, gone = dialog.offline, [], []
    until(lambda: group._stored)
    group._add_toast = toasts.append
    group.delete_button.emit("clicked")
    until(lambda: toasts)
    toasts[0].connect("dismissed", gone.append)
    dialog.add_toast(toasts[0])
    group.button.emit("clicked")
    until(lambda: gone)
    assert group._undo is None
    group.button.emit("clicked")


def test_an_unexpected_end_is_told_too(user, dialog, monkeypatch):
    """Such an exception has no `kind`."""
    toasts = []
    monkeypatch.setattr(user.window, "toast", lambda title, *_: toasts.append(title))

    def broken(*_args):
        raise ValueError

    monkeypatch.setattr(user.window.client, "has_tile", broken)
    dialog.offline.button.emit("clicked")
    dialog.close()
    until(lambda: toasts)
    assert toasts == ["The offline map is not complete"]
