"""Names, versions and pins that several files must agree on."""

import re
import sys
from xml.etree import ElementTree

import semita
from tests.conftest import ROOT

sys.path.insert(0, str(ROOT / "build-aux"))
import nightly  # noqa: E402

DESKTOP = (ROOT / "data/de.nexumia.Semita.desktop").read_text(encoding="utf-8")
METAINFO = (ROOT / "data/de.nexumia.Semita.metainfo.xml").read_text(encoding="utf-8")


def test_versions_agree():
    meson = (ROOT / "meson.build").read_text(encoding="utf-8")
    assert re.search(r"version: '([^']+)'", meson)[1] == semita.VERSION
    release = ElementTree.fromstring(METAINFO).find("releases/release")
    assert (release.get("version") if release is not None else "0.0.0") == semita.VERSION


def test_visible_name():
    assert f"\nName={semita.NAME}\n" in DESKTOP
    assert ElementTree.fromstring(METAINFO).findtext("name") == semita.NAME
    assert "c3nav" not in semita.NAME.lower()


def test_nightly_variant():
    app_id = "de.nexumia.Semita.Devel"
    assert "\nName=Venue Map (Nightly)\n" in nightly.nightly(DESKTOP, app_id)
    root = ElementTree.fromstring(nightly.nightly(METAINFO, app_id))
    assert root.findtext("id") == app_id


def test_one_toolkit_pin():
    files = [
        ROOT / "de.nexumia.Semita.yml",
        ROOT / ".pre-commit-config.yaml",
        *(ROOT / ".github/workflows" / f"{n}.yml" for n in ("flatpak", "release", "update-check")),
    ]
    pins = set()
    for path in files:
        text = path.read_text(encoding="utf-8")
        found = re.findall(r"(?:commit: |rev: |phosh-toolkit/\S+@)([0-9a-f]{40})", text)
        assert found, path
        pins.add(found[0])
    assert len(pins) == 1


def test_flatpak_permissions():
    """A new one needs its line in docs/privacy.md."""
    text = (ROOT / "de.nexumia.Semita.yml").read_text(encoding="utf-8")
    block = text[text.index("finish-args:") : text.index("modules:")]
    granted = re.findall(r"^  - (--\S+)$", block, re.MULTILINE)
    assert granted == [
        "--share=ipc",
        "--socket=fallback-x11",
        "--socket=wayland",
        "--device=dri",
        "--share=network",
        "--system-talk-name=org.freedesktop.NetworkManager",
    ]
    explained = (ROOT / "docs/privacy.md").read_text(encoding="utf-8")
    assert all(f"`{argument}`" in explained for argument in granted)
