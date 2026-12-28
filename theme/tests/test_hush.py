"""A silenced program is silent: which ones, and what the sound system does with them."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import blackwall_hush as hush  # noqa: E402


def one(name, *binaries, player=False, browser=False):
    return {"names": {name}, "binaries": set(binaries), "player": player, "browser": browser}


CHAT, SONGS, WEB = one("whatsapp desktop", "whatsapp"), one("spotify", "spotify", player=True), one("google-chrome", browser=True)
OPEN = [("WhatsApp Desktop", "whatsapp"), ("Spotify", "spotify"), ("google-chrome", "chrome"), ("kitty", "kitty")]


def test_a_silenced_chat_is_hushed_until_it_is_in_front():
    assert hush.hushed([CHAT], OPEN, "kitty", set()) == ["whatsapp"]
    assert hush.hushed([CHAT], OPEN, "whatsapp", set()) == []
    assert hush.hushed([CHAT], [], "kitty", set()) == ["whatsapp"]          # only in the tray
    assert hush.hushed([CHAT], OPEN, "kitty", {"whatsapp"}) == ["whatsapp"]
    assert hush.hushed([], OPEN, "kitty", set()) == []


def test_songs_and_videos_go_on():
    assert hush.hushed([SONGS], OPEN, "kitty", set()) == []
    assert hush.hushed([WEB], OPEN, "kitty", {"chrome"}) == []
    assert hush.hushed([WEB], OPEN, "kitty", set()) == ["chrome"]


def test_nobody_else_is_hushed_along():
    shared = [("obsidian", "electron39"), ("app-one", "chrome"), ("google-chrome", "chrome")]
    assert hush.hushed([one("obsidian", "electron39")], shared[:1], "kitty", set()) == []
    assert hush.hushed([one("app-one")], shared, "kitty", set()) == []


@pytest.mark.skipif(not all(map(shutil.which, ("pipewire", "wireplumber", "pw-play", "pw-dump", "pw-metadata"))), reason="no PipeWire")
def test_the_sound_system_sends_them_away(tmp_path):
    """A private PipeWire with one speaker; the real one is not touched."""
    for name in ("run", "state", "config/pipewire/pipewire.conf.d", "config/wireplumber/wireplumber.conf.d"):
        (tmp_path / name).mkdir(parents=True)
    (tmp_path / "run").chmod(0o700)
    (tmp_path / "data").mkdir()
    (tmp_path / "data/wireplumber").symlink_to(ROOT / "home/.local/share/wireplumber")
    rules = tmp_path / "config/wireplumber/wireplumber.conf.d"
    (rules / "60.conf").symlink_to(ROOT / "home/.config/wireplumber/wireplumber.conf.d/60-blackwall-hush.conf")
    (rules / "90.conf").write_text("wireplumber.profiles = { main = { hardware.audio = disabled, hardware.bluetooth = disabled, "
                                   "hardware.video-capture = disabled, support.reserve-device = disabled } }\n")
    (tmp_path / "config/pipewire/pipewire.conf.d/s.conf").write_text(
        "context.objects = [ { factory = adapter args = { factory.name = support.null-audio-sink node.name = speaker "
        "media.class = Audio/Sink audio.position = [ FL FR ] priority.session = 1000 } } ]\n")
    sound = tmp_path / "a.wav"
    with wave.open(str(sound), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(48000), w.writeframes(b"\0" * 48000 * 2 * 30)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PIPEWIRE", "PULSE"))}
    env |= {"XDG_RUNTIME_DIR": str(tmp_path / "run"), "XDG_CONFIG_HOME": str(tmp_path / "config"), "XDG_DATA_HOME": str(tmp_path / "data"),
            "XDG_STATE_HOME": str(tmp_path / "state"), "DBUS_SESSION_BUS_ADDRESS": "unix:path=/nowhere"}
    running = []

    def start(*words):
        running.append(subprocess.Popen(words, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

    def play(name):
        start("pw-play", "-P", f"{{ application.process.binary = {name} node.name = {name} }}", str(sound))

    def tell(*names):
        subprocess.run(["pw-metadata", "-n", "default", "0", hush.KEY, "\n".join(names)], env=env, capture_output=True, timeout=5)
        time.sleep(0.4)

    def heard_on(name, want):
        got = None
        for _ in range(40):
            time.sleep(0.1)
            try:
                all_ = json.loads(subprocess.run(["pw-dump"], env=env, capture_output=True, text=True, timeout=5).stdout)
            except ValueError:
                continue
            names = {o["id"]: o["info"]["props"].get("node.name") for o in all_ if o["type"].endswith(":Node")}
            got = {names.get(o["info"]["input-node-id"]) for o in all_ if o["type"].endswith(":Link") and names.get(o["info"]["output-node-id"]) == name}
            if got == {want}:
                return True
        pytest.fail(f"{name} plays on {got}, not on {want}")
    try:
        start("pipewire")
        time.sleep(0.5)
        start("wireplumber")
        play("early")
        heard_on("early", "speaker")
        tell("chat", "early")
        play("chat"), play("other")
        heard_on("chat", "blackwall-hush"), heard_on("other", "speaker"), heard_on("early", "speaker")
        tell("early")                       # its window comes to the front
        heard_on("chat", "speaker")
        tell("chat")                        # and is left again: what is heard goes on
        time.sleep(0.5)
        heard_on("chat", "speaker")
    finally:
        for p in reversed(running):
            p.terminate()
        for p in running:
            p.wait(5)
