"""The user's position in the app: consent, the button, following it and
routes from it."""
# ruff: noqa: F811

import gi
import pytest

gi.require_version("Adw", "1")
from gi.repository import Adw  # noqa: E402

from semita.api import Client  # noqa: E402
from semita.api.models import Location  # noqa: E402
from semita.position import Fix, Locator, Reason, State  # noqa: E402
from semita.ui import positioning  # noqa: E402
from semita.ui.plan_page import PlanPage  # noqa: E402
from semita.ui.search_page import SearchPage  # noqa: E402
from semita.ui.widgets import PlaceRow  # noqa: E402
from semita.venue.state import StateFile  # noqa: E402
from tests import recorded_server  # noqa: E402
from tests.test_ui import inside, server, until, user  # noqa: E402, F401


class PlayedLocator(Locator):
    """In the state the test wants; never scans."""

    def __init__(self, client):
        super().__init__(client)
        self.asked = 0
        self.seen = []

    def refresh(self):
        self.asked += 1

    def set_visible(self, visible):
        self.seen.append(visible)

    def tell(self, state, reason=None, fix=None):
        self._outcome = (state, reason)
        self._update(fix)


@pytest.fixture(autouse=True)
def played(monkeypatch):
    monkeypatch.setattr(positioning, "make_locator", PlayedLocator)


@pytest.fixture
def toasts(user, monkeypatch):
    shown = []
    monkeypatch.setattr(user.window, "toast", lambda title, *_: shown.append(title))
    return shown


def fix(user, level=2, x=290.0, y=210.0):
    place = user.window.venue.bare_point(level, x, y)
    return Fix(level, x, y, 4.5, 0, place)


def locator(user):
    return user.window.positioning.locator


def allow(user):
    user.window.positioning.allowed = True


def answer(user, response):
    user.do("locate")
    dialog = user.window.get_visible_dialog()
    assert isinstance(dialog, Adw.AlertDialog)
    dialog.emit("response", response)
    dialog.force_close()
    return dialog


def asked_route(user):
    """What the last question for a route sent."""
    return [body for line, _, body in user.server.requests if line.startswith("POST")][-1]


def test_nothing_starts_before_the_user_agreed(user):
    user.ready()
    assert locator(user).state is State.OFF and not locator(user).asked
    dialog = answer(user, "cancel")
    for word in ("Wi-Fi", "signal strengths", "127.0.0.1", "Other networks are never sent"):
        assert word in dialog.get_body()
    assert locator(user).state is State.OFF
    assert not user.window.state.locating


def test_the_consent_counts_for_one_server_and_is_kept(user):
    user.ready()
    answer(user, "allow")
    assert locator(user).state is State.SEARCHING
    address = user.window.client.server
    other = recorded_server.serve()
    user.window.open(Client(other.url, "en"))
    assert locator(user).state is State.OFF
    user.window.open(Client(address, "en"))
    assert locator(user).state is State.SEARCHING
    other.stop()


def test_a_kept_value_that_is_no_yes_is_a_no(user):
    user.window.state.state.locating = "false"
    assert not user.window.positioning.allowed


def test_the_position_is_followed_until_the_map_is_moved(user):
    user.ready()
    allow(user)
    view = user.window.map
    before = view.view
    locator(user).tell(State.LOCATED, fix=fix(user))
    # Without a tap the map stays where it is.
    assert view._overlays.position.accuracy == 4.5
    assert view.view == before and not user.window.positioning.following
    user.do("locate")
    until(lambda: round(view.view.x) == 290 and view.motion._animation is None)
    assert view.view.zoom >= positioning.NEAR
    locator(user).tell(State.LOCATED, fix=fix(user, 214, 320.0))
    assert view.level == 214
    until(lambda: round(view.view.x) == 320 and view.motion._animation is None)
    assert user.window.positioning.following
    view.emit("moved")
    locator(user).tell(State.LOCATED, fix=fix(user, 214, 350.0))
    assert view.motion._animation is None and not user.window.positioning.following
    locator(user).tell(State.SEARCHING)
    assert view._overlays.position is None


@pytest.mark.parametrize("elsewhere", ["place", "level"])
def test_going_elsewhere_ends_following(user, elsewhere):
    user.ready()
    allow(user)
    locator(user).tell(State.LOCATED, fix=fix(user))
    user.do("locate")
    if elsewhere == "place":
        user.window.places.choose(user.window.venue.by_id[476])
        until(lambda: not user.window.positioning.following)
    else:
        user.window.map.set_level(214)
        assert not user.window.positioning.following


def test_a_problem_is_told_once_per_tap(user, toasts):
    user.ready()
    allow(user)
    locator(user).tell(State.UNAVAILABLE, Reason.WIFI_OFF)
    assert not toasts
    user.do("locate")
    assert toasts == ["Turn on Wi-Fi to be found"]
    locator(user).tell(State.SEARCHING)
    user.do("locate")
    locator(user).tell(State.NOT_AT_VENUE)
    locator(user).tell(State.UNAVAILABLE, Reason.OFFLINE)
    assert len(toasts) == 2
    assert user.window.positioning.button.get_tooltip_text() == "No connection to the map server"


def test_every_problem_has_a_text(user):
    user.ready()
    allow(user)
    for reason in Reason:
        locator(user).tell(State.UNAVAILABLE, reason)
        assert 0 < len(user.window.positioning.button.get_tooltip_text()) <= 32


def test_only_while_the_map_is_seen(user):
    user.ready()
    seen = locator(user).seen
    user.do("search")
    until(lambda: seen[-1] is False)
    user.window.navigation.pop()
    until(lambda: seen[-1] is True)


def nothing(user):
    pass


def revoke(user):
    user.window.positioning.allowed = False


def other_level(user):
    user.window.map.set_level(214)


def small_drag(user):
    view = user.window.map
    view.emit("moved")
    view.set_view(view.view.panned(40, 0))


def walk_on(user):
    small_drag(user)
    locator(user).tell(State.LOCATED, fix=fix(user, x=700.0))


@pytest.mark.parametrize("then", [nothing, revoke, other_level, small_drag, walk_on])
@pytest.mark.parametrize("other_server", [False, True], ids=["close", "server"])
def test_a_view_of_the_position_is_never_stored(user, then, other_server):
    user.ready()
    user.window.state.view = before = (2, 600.0, 300.0, 1.0)
    allow(user)
    locator(user).tell(State.LOCATED, fix=fix(user))
    user.do("locate")
    view = user.window.map
    until(lambda: round(view.view.x) == 290 and view.motion._animation is None)
    then(user)
    address, state = user.window.client.server, user.window.state
    if other_server:
        user.window.open(Client(address, "en"))
    else:
        user.window.close()
    assert state.view == StateFile(address).view == before


def test_a_view_elsewhere_is_stored_again(user):
    user.ready()
    allow(user)
    locator(user).tell(State.LOCATED, fix=fix(user))
    user.do("locate")
    view = user.window.map
    until(lambda: round(view.view.x) == 290 and view.motion._animation is None)
    view.centre_on(600, 300)
    until(lambda: round(view.view.x) == 600 and view.motion._animation is None)
    user.window.close()
    assert round(user.window.state.view[1]) == 600


def test_a_route_from_the_position_does_not_give_it_away(user):
    """The map shows its first step without following."""
    user.ready()
    user.window.state.view = before = (2, 600.0, 300.0, 1.0)
    allow(user)
    locator(user).tell(State.LOCATED, fix=fix(user))
    user.window.map.fit((290, 210, 310, 220), 2)
    until(lambda: user.window.map.motion._animation is None)
    locator(user).tell(State.LOCATED, fix=fix(user, x=700.0))
    user.window.close()
    assert user.window.state.view == before


def test_closing_the_window_stops_it(user):
    user.ready()
    allow(user)
    user.window.close()
    assert locator(user).state is State.OFF


def test_a_route_from_the_position(user):
    user.ready()
    allow(user)
    locator(user).tell(State.LOCATED, fix=fix(user))
    user.choose("marseille wc left")
    user.do("route-to-here")
    page = user.on(PlanPage)
    assert user.window.routes.origin.title == "My Position"
    until(lambda: not user.window.routes.busy)
    assert b'"origin": "c:0:290.00:210.00"' in asked_route(user)
    # Asked again after a few steps, it starts where the user is then.
    locator(user).tell(State.LOCATED, fix=fix(user, x=300.0))
    user.window.routes.find()
    until(lambda: not user.window.routes.busy)
    assert b'"origin": "c:0:300.00:210.00"' in asked_route(user)
    assert user.page is page


def test_the_position_is_offered_as_the_start_only(user):
    user.ready()
    allow(user)
    locator(user).tell(State.LOCATED, fix=fix(user))
    user.do("route")
    user.on(PlanPage)
    user.window.routes.pick("destination")
    page = user.on(SearchPage)
    assert "My Position" not in [row.place.title for row in inside(page._ideas, PlaceRow)]
    user.window.navigation.pop()
    user.window.routes.pick("origin")
    until(lambda: user.page is not page and isinstance(user.page, SearchPage))
    row = inside(user.page._ideas, PlaceRow)
    mine = next(r for r in row if r.place.title == "My Position")
    mine.emit("activated")
    assert user.window.routes.origin.id == "c:0:290.00:210.00"
    assert isinstance(user.window.routes.origin, Location)
    assert not user.window.state.recent  # never kept


def test_a_toast_leaves_the_buttons_over_the_map_free(user):
    user.ready()
    page = user.window.map_page
    low = page.corner.get_margin_bottom()
    toast = user.window.toast("One")
    assert page.corner.get_margin_bottom() > low and page._floors.get_margin_bottom() > 0
    toast.dismiss()
    until(lambda: page.corner.get_margin_bottom() == low)
    assert page._floors.get_margin_bottom() == 0


def test_the_question_is_asked_once(user):
    """`app.locate` may come again while it is open."""
    user.ready()
    user.do("locate")
    first = user.window.get_visible_dialog()
    user.do("locate")
    assert user.window.get_visible_dialog() is first
    first.emit("response", "cancel")
    first.force_close()
    user.do("locate")
    second = user.window.positioning._question
    assert second is not first
    # Another server is another question.
    user.window.open(Client("http://127.0.0.1:1", "en"))
    assert user.window.positioning._question is None
    second.emit("response", "allow")
    assert not user.window.positioning.allowed
