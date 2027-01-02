"""Pictures and sound from the laptop's own models, asked for and shown in a chat."""
from pathlib import Path

import pytest

from archpilot import commands, media


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(media, "OUT", tmp_path / "out")
    for name in ("one/flux.png", "two/a song.wav", "three/h3.mp4", "four/log.txt"):
        (tmp_path / "out" / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "out" / name).write_text("x")
    (tmp_path / "secret.png").write_text("x")
    return tmp_path / "out"


def test_what_was_made_leaves_the_text_and_becomes_a_path(out):
    words, made = media.split("Here:\n\n![flux](http://localhost:8685/ai/files/one/flux.png)\n\n<audio>\nhttp://localhost:8685/ai/files/two/a%20song.wav\n</audio>\n\n<video>\nhttp://127.0.0.1:8685/ai/files/three/h3.mp4\n</video>\n\nFLUX, 12 s")
    assert made == [str(out / n) for n in ("one/flux.png", "two/a song.wav", "three/h3.mp4")]
    assert words == "Here:\n\nFLUX, 12 s"
    assert [media.kind(p) for p in made] == ["picture", "sound", "video"]


@pytest.mark.parametrize("name", ["../secret.png", "%2e%2e/secret.png", "one/gone.png", "four/log.txt"])
def test_nothing_else_on_the_disk_is_shown(out, name):
    text = f"![x](http://localhost:8685/ai/files/{name})"
    assert media.split(text) == (text, [])


def test_other_pictures_and_plain_answers_stay_as_they_are(out):
    for text in ("no pictures", "![x](https://example.com/ai/files/one/flux.png)", "see http://localhost:8685/ai/files/one/flux.png"):
        assert media.split(text) == (text, [])


def test_the_commands():
    made = commands.parse("picture a Fox  in the snow")
    assert (made.kind, made.args) == ("make", {"model": "flux", "text": "a Fox  in the snow"})
    assert commands.parse("say გამარჯობა").args["model"] == "natia"
    assert commands.parse("say hello").args["model"] == "phonon"
    assert commands.parse("song").failed and not commands.parse("enlarge").failed
    assert commands.parse("unload").args == {"do": "unload"}
