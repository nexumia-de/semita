"""The About dialog with licence and data notes."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402
from phosh_toolkit import feedback, release_notes  # noqa: E402

from semita import APP_ID, NAME, REPO, REPO_URL, SUPPORT_URL, VERSION_LABEL  # noqa: E402


def about_dialog(source_metainfo):
    dialog = Adw.AboutDialog(
        application_name=NAME,
        application_icon=APP_ID,
        version=VERSION_LABEL,
        developer_name="suitably",
        website=REPO_URL,
        issue_url=feedback.issue_url(REPO, VERSION_LABEL),
        license_type=Gtk.License.AGPL_3_0,
        comments="Indoor maps and routes from c3nav servers. An independent project, "
        "not affiliated with c3nav or its events.",
    )
    # "What's New" from the metainfo, the same text GNOME Software shows.
    release_notes.add_to(dialog, APP_ID, source_metainfo)
    dialog.add_link("Support Development", SUPPORT_URL)
    dialog.add_link("c3nav Project", "https://github.com/c3nav/c3nav")
    return dialog
