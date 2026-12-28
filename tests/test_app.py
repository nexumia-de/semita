from semita.about import about_dialog
from semita.main import SOURCE_METAINFO
from semita.window import Window


def test_window_starts_on_the_map_page(app):
    window = Window(app)
    assert window.navigation.get_visible_page().get_tag() == "map"
    assert window.get_size_request() == (360, 294)
    window.destroy()


def test_menu_actions_exist(app):
    for name in ("about", "quit", "report-problem", "whats-new"):
        assert app.lookup_action(name), name


def test_about_names_the_app(app):
    dialog = about_dialog(SOURCE_METAINFO)
    assert dialog.get_application_name() == "Venue Map"
    assert "nexumia-de/semita" in dialog.get_issue_url()
