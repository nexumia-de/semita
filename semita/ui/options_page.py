"""How routes are found: built from what the server offers."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from semita.ui.texts import capitalised  # noqa: E402

WAYS = "waytype_"


class OptionsPage(Adw.NavigationPage):
    """`form` are the OptionFields, `defaults` the server's RouteOptions,
    `chosen` the user's or None. `changed(options)` runs after each change,
    with None for the server's defaults."""

    def __init__(self, form, defaults, chosen, changed):
        super().__init__(title="Route Options")
        self._defaults = defaults
        self._options = chosen or defaults
        self._changed = changed
        self._filling = False
        self._rows = []
        page = Adw.PreferencesPage()
        for title, fields in (
            ("", [field for field in form if not field.name.startswith(WAYS)]),
            ("Ways", [field for field in form if field.name.startswith(WAYS)]),
        ):
            if fields:
                page.add(self._group(title, fields))
        reset = Gtk.Button(label="Use Default Options", hexpand=True, height_request=44)
        reset.connect("clicked", self._reset)
        # Rarely used: at the end of the page, not in a bar.
        last = Adw.PreferencesGroup()
        last.add(reset)
        page.add(last)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)
        self._fill()

    def _group(self, title, fields):
        group = Adw.PreferencesGroup(title=title)
        for field in fields:
            titles = [capitalised(title) for _, title in field.choices]
            row = Adw.ComboRow(
                title=capitalised(field.label),
                use_markup=False,
                model=Gtk.StringList.new(titles),
            )
            row.connect("notify::selected", self._selected, field)
            self._rows.append((row, field))
            group.add(row)
        return group

    def _fill(self):
        self._filling = True
        for row, field in self._rows:
            names = [name for name, _ in field.choices]
            value = self._options.choice(field.name) or field.value
            if value in names:
                row.set_selected(names.index(value))
        self._filling = False

    def _selected(self, row, _property, field):
        if self._filling:
            return
        choice = field.choices[row.get_selected()][0]
        self._options = self._options.with_choice(field.name, choice)
        self._changed(self._options)

    def _reset(self, *_):
        self._options = self._defaults
        self._fill()
        self._changed(None)
