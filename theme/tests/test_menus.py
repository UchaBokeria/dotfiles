"""The menu client, the pictures of notifications and what plays."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import blackwall_glyphs as glyphs  # noqa: E402


def script(name):
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"), str(ROOT / "scripts" / name))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


@pytest.mark.parametrize("app,title,name", [
    ("blackwall", "Reminder", "reminders"), ("blackwall", "Could not connect to the VPN", "vpn"),
    ("blackwall", "Battery at 10%", "battery"), ("kitty", "Claude Code · archrice", "ai"),
    ("screen recording", "Recording saved", "record"), ("blackwall", "something else", "bell"),
])
def test_a_notification_without_a_picture_gets_one(app, title, name):
    assert glyphs.icon_for(app, title) == str(glyphs.OWN / f"blackwall-{name}.svg")


def test_every_topic_has_its_picture():
    missing = [n for _, n in glyphs.TOPICS if not (glyphs.OWN / f"blackwall-{n}.svg").exists()]
    assert not missing


def test_a_picture_that_was_named_is_kept(tmp_path):
    mine = tmp_path / "mine.png"
    mine.write_bytes(b"x")
    assert glyphs.icon_for("blackwall", "Reminder", str(mine)) == str(mine)


def test_an_icon_name_cannot_leave_the_icon_folders():
    assert glyphs.themed("../../etc/passwd") == ""


def test_covers_come_from_files_or_spotify_only(tmp_path, monkeypatch):
    media = script("blackwall-media")
    monkeypatch.setattr(media.urllib.request, "urlopen", lambda *a, **k: pytest.fail("asked the network"))
    picture = tmp_path / "a b.png"
    picture.write_bytes(b"x")
    assert media.cover(picture.as_uri()) == str(picture)
    assert media.cover("https://example.com/a.jpg") == ""
    assert media.cover("http://i.scdn.co/image/1") == ""
