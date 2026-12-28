"""The first page: the map, its buttons and the bar below it."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402
from phosh_toolkit import widgets as toolkit  # noqa: E402

from semita import NAME  # noqa: E402
from semita.map import FloorSwitcher  # noqa: E402
from semita.ui.filter_chip import FilterChip  # noqa: E402
from semita.ui.place_card import PlaceCard  # noqa: E402
from semita.ui.route_card import RouteCard  # noqa: E402
from semita.ui.widgets import bar, icon_button  # noqa: E402

_MODIFIERS = Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK

# Pixels a toast takes at the lower edge of the map.
TOAST = 64


class MapPage(Adw.NavigationPage):
    """`map` is the MapView or None. `corner` is an empty box over the
    map's lower left corner; positioning.py puts its button there.
    `filter_chip` is over its upper left one (filters.py)."""

    def __init__(self):
        super().__init__(title=NAME, tag="map")
        self.map = None
        self.title_widget = Adw.WindowTitle(title=NAME)
        header = Adw.HeaderBar(title_widget=self.title_widget)
        header.pack_end(_menu_button())
        self.banner = Adw.Banner(button_label="Try Again", action_name="win.retry")
        self.corner = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=6,
            halign=Gtk.Align.START,
            valign=Gtk.Align.END,
            margin_start=12,
            margin_bottom=12,
        )
        self.filter_chip = FilterChip()
        self._floors = None  # the FloorSwitcher
        self._toasts_shown = 0
        self.place_card = PlaceCard()
        self.route_card = RouteCard()
        # What the map is used for right now; no pages with a way back.
        self._bars = Gtk.Stack(vhomogeneous=False)
        self.schedule_button = icon_button("semita-schedule-symbolic", "Schedule", "win.schedule")
        self.schedule_button.set_visible(False)
        self._bars.add_named(_search_bar(self.schedule_button), "search")
        self._bars.add_named(self.place_card, "place")
        self._bars.add_named(self.route_card, "route")
        # Not a bottom bar of the toolbar view: libadwaita 1.5 gives those
        # the height of unwrapped text.
        self._bottom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self._bottom.append(Gtk.Separator())
        self._bottom.append(bar(self._bars))
        self._content = Adw.Bin(vexpand=True)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.toasts = Adw.ToastOverlay(child=self._content)
        body.append(self.toasts)
        body.append(self._bottom)
        self._view = Adw.ToolbarView(content=body)
        self._view.add_top_bar(header)
        self._view.add_top_bar(self.banner)
        self.set_child(self._view)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)
        self.show_loading()

    # What fills the page

    def show_loading(self):
        self._show(toolkit.loading_page())

    def show_error(self, title, description):
        page = Adw.StatusPage(
            icon_name="network-error-symbolic", title=title, description=description
        )
        button = Gtk.Button(label="Try Again", halign=Gtk.Align.CENTER, action_name="win.retry")
        button.set_css_classes(["pill", "suggested-action"])
        page.set_child(button)
        self._show(page)

    def show_map(self, map_view):
        for kept in (self.corner, self.filter_chip):
            if kept.get_parent():
                kept.get_parent().remove_overlay(kept)
        overlay = Gtk.Overlay(child=map_view)
        self._floors = FloorSwitcher(map_view)
        overlay.add_overlay(self._floors)
        overlay.add_overlay(self.corner)
        overlay.add_overlay(self.filter_chip)
        self._lift()
        self._show(overlay)
        self.map = map_view
        self._bottom.set_visible(True)

    def mark_levels(self, levels, why=""):
        """A dot on the level buttons of `levels` (FloorSwitcher.mark)."""
        if self._floors is not None:
            self._floors.mark(levels, why)

    def _show(self, content):
        self.map = None
        self._content.set_child(content)
        self._bottom.set_visible(False)

    # Toasts

    def add_toast(self, toast):
        """Above the bar and below the buttons over the map."""
        self._toasts_shown += 1
        toast.connect("dismissed", self._toast_gone)
        self._lift()
        self.toasts.add_toast(toast)

    def _toast_gone(self, _toast):
        self._toasts_shown -= 1
        self._lift()

    def _lift(self):
        room = TOAST if self._toasts_shown else 0
        self.corner.set_margin_bottom(12 + room)
        if self._floors is not None:
            self._floors.set_margin_bottom(room)

    # The bar

    @property
    def shown_bar(self):
        return self._bars.get_visible_child_name()

    def show_bar(self, name):
        """ "search", "place" or "route"."""
        self._bars.set_visible_child_name(name)

    def when_laid_out(self, call):
        """Run `call` once a changed bar has given the map its new size, so
        that a flight ends in the middle of it."""
        frames = [0]

        def tick(*_):
            frames[0] += 1
            if frames[0] < 2:
                return True
            call()
            return False

        self.add_tick_callback(tick)

    def _key(self, _controller, key, _code, state):
        """Typing searches, Escape closes the place."""
        if self.map is None or state & _MODIFIERS:
            return Gdk.EVENT_PROPAGATE
        if key == Gdk.KEY_Escape and self.shown_bar == "place":
            self.activate_action("win.close-place")
            return Gdk.EVENT_STOP
        letter = chr(Gdk.keyval_to_unicode(key))
        if letter.isalnum():
            self.activate_action("win.search-for", GLib.Variant("s", letter))
            return Gdk.EVENT_STOP
        return Gdk.EVENT_PROPAGATE


def _search_bar(schedule):
    """Looks like a field, opens the search page: no keyboard over the map.
    `schedule`: the button for it, shown for events that have one."""
    content = Gtk.Box(spacing=12)
    content.append(Gtk.Image(icon_name="system-search-symbolic"))
    content.append(Gtk.Label(label="Search Places", xalign=0, hexpand=True))
    box = Gtk.Box(spacing=6)
    box.append(Gtk.Button(child=content, hexpand=True, action_name="win.search"))
    box.append(schedule)
    box.append(icon_button("semita-categories-symbolic", "Categories", "win.categories"))
    box.append(icon_button("semita-route-symbolic", "Plan Route", "win.route"))
    return box


def _menu_button():
    menu = Gio.Menu()
    menu.append("Preferences", "win.preferences")
    menu.append("What's New", "app.whats-new")
    menu.append("Report a Problem…", "app.report-problem")
    menu.append(f"About {NAME}", "app.about")
    button = Gtk.MenuButton(
        icon_name="open-menu-symbolic", menu_model=menu, primary=True, tooltip_text="Main Menu"
    )
    button.update_property([Gtk.AccessibleProperty.LABEL], ["Main Menu"])
    return button
