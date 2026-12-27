"""What the media capsule of the bar is told."""
import json
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
loader = SourceFileLoader("blackwall_media", str(ROOT / "scripts/blackwall-media"))
media = module_from_spec(spec_from_loader(loader.name, loader))
loader.exec_module(media)
NOW = {"on": True, "playing": True, "player": "spotify", "title": "This & <that>", "artist": "Somebody", "art": ""}


def test_a_title_cannot_break_the_markup_and_carries_its_progress():
    line = media.bar_line(NOW, 7)
    assert "This &amp; &lt;that&gt;" in line["text"] and line["class"] == ["playing", "p7"]


def test_nothing_is_left_when_nothing_plays():
    off = NOW | {"on": False, "playing": False}
    assert media.bar_line(off, 0)["text"] == ""
    assert all(json.loads(b)["text"] == "" for b in media.buttons(off).values())


def test_a_live_stream_and_a_song_know_how_far_they_are(monkeypatch):
    monkeypatch.setattr(media, "ask", lambda *_: "5000000\t")
    assert media.progress("x") == (0, 30)
    monkeypatch.setattr(media, "ask", lambda *_: "120000000\t240000000")
    assert media.progress("x")[0] == 10
