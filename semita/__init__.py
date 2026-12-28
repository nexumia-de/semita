"""Semita (Venue Map): indoor maps and routes from c3nav for Phosh phones."""

try:
    from semita.config import APP_ID, BUILD_LABEL
except ImportError:  # run from the source tree, config.py is not built
    APP_ID = "de.nexumia.Semita"
    BUILD_LABEL = ""
VERSION = "0.2.0"
# The nightly app is built from every push to main.
NIGHTLY = APP_ID.endswith(".Devel")
NAME = "Venue Map (Nightly)" if NIGHTLY else "Venue Map"
# About dialog, e.g. "0.1.0 (main · 8534d2c)" for a nightly build.
VERSION_LABEL = f"{VERSION} ({BUILD_LABEL})" if BUILD_LABEL else VERSION
REPO = "nexumia-de/semita"
REPO_URL = f"https://github.com/{REPO}"
# Voluntary support for development (phosh-toolkit docs/support.md).
SUPPORT_URL = "https://liberapay.com/suitably"
# Sent with every HTTP request.
USER_AGENT = f"Semita/{VERSION} (+{REPO_URL})"
