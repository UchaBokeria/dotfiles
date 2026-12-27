"""Choosing a song from Spotify: only its own page is let in, and only what can be played comes out."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "settings"), str(ROOT / "theme")]
pytest.importorskip("gi")

ID = "70LcF31zb1H0PyJoS1Sx1r"


def test_only_what_can_be_played():
    from blackwall_settings.songs import clean, link_title
    good = {"uri": f"spotify:track:{ID}", "title": "Creep", "about": "Radiohead", "cover": "https://i.scdn.co/image/x"}
    assert clean([good, good, {"uri": "spotify:artist:" + ID, "title": "x"}, {"uri": "file:///etc/passwd", "title": "x"}, "x", {"uri": good["uri"]}]) == [good]
    assert clean(None) == []
    assert link_title(b'{"title": "Creep"}') == ("Creep", "")
    assert link_title(b"<html>") == ("Spotify link", "")


@pytest.mark.parametrize("origin, enters", [("https://xpui.app.spotify.com", True), ("https://example.com", False)])
def test_only_spotify_gets_in(monkeypatch, origin, enters):
    from blackwall_settings import songs
    from gi.repository import GLib, Soup
    monkeypatch.setattr(songs, "PORT", 47894)
    loop, heard = GLib.MainLoop(), []
    door = songs.Door(lambda: door.ask("search", "creep", lambda items, error: (heard.append((items, error)), loop.quit())))
    net = Soup.Session()

    def came(net, answer):
        try:
            line = net.websocket_connect_finish(answer)
        except GLib.Error:
            return loop.quit()
        heard.append(line)                  # kept, or it is gone
        line.connect("message", lambda l, _k, data: l.send_text(json.dumps(
            {"id": json.loads(data.get_data())["id"], "items": [{"uri": f"spotify:track:{ID}", "title": "Creep"}]})))
    net.websocket_connect_async(Soup.Message.new("GET", "ws://127.0.0.1:47894/songs"), origin, None, 0, None, came)
    GLib.timeout_add_seconds(5, loop.quit)
    loop.run()
    door.close()
    assert bool(heard) == enters
    if enters:
        assert heard[-1][0][0]["title"] == "Creep"
