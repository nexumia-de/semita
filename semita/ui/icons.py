"""Symbolic icons for the server's icon names: Material Symbols, or file
names of the web client in route steps. `semita-…` are the app's own."""

PLACE = "mark-location-symbolic"
STEP = "semita-ahead-symbolic"

_PLACES = {
    "category": "applications-science-symbolic",
    "door_open": "system-log-out-symbolic",
    "elevator": "semita-elevator-symbolic",
    "group": "system-users-symbolic",
    "info": "help-about-symbolic",
    "layers": "view-list-symbolic",
    "local_bar": "emoji-food-symbolic",
    "local_hospital": "semita-first-aid-symbolic",
    "my_location": "semita-locate-on-symbolic",
    "music_note": "emblem-music-symbolic",
    "person": "avatar-default-symbolic",
    "record_voice_over": "audio-input-microphone-symbolic",
    "restaurant": "emoji-food-symbolic",
    "settings_input_antenna": "network-cellular-symbolic",
    "store": "package-x-generic-symbolic",
    "volume_off": "audio-volume-muted-symbolic",
    "wc": "semita-toilets-symbolic",
}
_STEPS = {
    "done": PLACE,
    "elevator": "semita-elevator-symbolic",
    "escalator": "semita-stairs-symbolic",
    "stairs": "semita-stairs-symbolic",
}


def for_place(place):
    return _PLACES.get(place.icon, PLACE)


def for_spot(place):
    """For a small disc on the map; None where only the common pin is
    left, which says nothing there."""
    return _PLACES.get(place.icon)


def star(favourite):
    """Filled for what the user marked, else its outline."""
    return "starred-symbolic" if favourite else "non-starred-symbolic"


def for_step(name):
    """`name`: "done", "more_vert", "stairs-up.svg" …"""
    return _STEPS.get(name.split(".")[0].split("-")[0], STEP)
