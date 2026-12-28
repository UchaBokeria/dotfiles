"""Which silenced programs may not make a sound right now.

Silencing hides a program's cards; the sound it plays itself has nothing to do
with those. This keeps a list of such programs, by the name of their binary, in
PipeWire's metadata, and `hush.lua` in WirePlumber sends what they start to play
to a sink nobody hears. Left out of the list:

    the program in front        a voice message or a call is meant to be heard
    players of music and video  Spotify's cards are silenced, not its songs
    whatever sounds already, and a browser with a player open
    a binary shared with a program that is not silenced (Electron, web apps)

`blackwall-quiet` calls publish() when a rule changes, its daemon runs follow().
"""
from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import time
from pathlib import Path

KEY = "blackwall.hush"
#: Binaries that only run other programs; their name says nothing.
RUNNERS = re.compile(r"^(electron\d*|python[\d.]*|java|node|bun|bwrap|gjs(-console)?|perl|ruby|wine.*|sh|bash|env)$")
_known: dict[str, dict] = {}
_last: list[str] | None = None


def program(app: str, entry: str) -> dict:
    """What is known of a program from its desktop file."""
    out = {"names": {app.lower()}, "binaries": set(), "player": False, "browser": False}
    if not entry:
        return out
    out["names"] |= {entry.lower(), entry.rsplit(".", 1)[-1].lower()}
    try:
        import shutil

        import gi
        gi.require_version("GioUnix", "2.0")
        from gi.repository import GioUnix
        info = GioUnix.DesktopAppInfo.new(entry + ".desktop")
        kinds = set((info.get_categories() or "").split(";"))
        out["player"], out["browser"] = bool(kinds & {"AudioVideo", "Audio", "Video", "Player"}), "WebBrowser" in kinds
        out["names"].add((info.get_startup_wm_class() or app).lower())
        if at := shutil.which(info.get_executable() or ""):
            out["binaries"] = {Path(at).name, Path(at).resolve().name}
    except Exception:           # noqa: BLE001 - no GLib or no such file: its windows still tell
        pass
    return out


def hushed(programs: list[dict], windows: list[tuple[str, str]], front: str, players: set[str]) -> list[str]:
    """The binaries to hush. `windows`: (class, binary); `front`: the binary of
    the focused window; `players`: the binaries that have a player open. Chat
    programs have one too, so it counts for browsers only."""
    out, silenced = set(), set().union(*(one["names"] for one in programs)) if programs else set()
    others = {binary for name, binary in windows if name.lower() not in silenced}
    for one in programs:
        if one["player"]:
            continue
        own = {binary for name, binary in windows if name.lower() in one["names"]} | one["binaries"]
        for binary in own:
            if binary and binary != front and binary not in others and not (one["browser"] and binary in players) and not RUNNERS.match(binary):
                out.add(binary)
    return sorted(out)


def binary_of(pid: int) -> str:
    try:
        return Path(os.readlink(f"/proc/{pid}/exe")).name.removesuffix(" (deleted)")
    except OSError:
        return ""


def hypr(name: str) -> Path:
    return Path(os.environ.get("XDG_RUNTIME_DIR", "/nowhere")) / "hypr" / os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "-") / name


def ask(what: str):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(2)
        s.connect(str(hypr(".socket.sock")))
        s.sendall(b"j/" + what.encode())
        got = b""
        while more := s.recv(65536):
            got += more
    return json.loads(got)


def open_players() -> set[str]:
    from gi.repository import Gio, GLib
    bus, out = Gio.bus_get_sync(Gio.BusType.SESSION), set()

    def call(name: str, path: str, face: str, what: str, args=None):
        return bus.call_sync(name, path, face, what, args, None, Gio.DBusCallFlags.NO_AUTO_START, 500).unpack()[0]
    own = ("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus")
    for name in call(*own, "ListNames"):
        if name.startswith("org.mpris.MediaPlayer2.") and not name.endswith(".playerctld"):
            try:
                out.add(binary_of(call(*own, "GetConnectionUnixProcessID", GLib.Variant("(s)", (name,)))))
            except GLib.Error:
                continue
    return out


def publish(state: dict, entry_of, again: bool = False) -> list[str]:
    """Write the list, when it is another one than last time or `again`."""
    global _last
    names: list[str] = []
    try:
        if apps := [one["app"] for one in state.values()]:
            for app in apps:
                if app not in _known:
                    _known[app] = program(app, entry_of(app))
            pairs, front = [], ""
            for one in ask("clients"):
                binary = binary_of(one.get("pid", 0))
                pairs.append((one.get("class", ""), binary))
                if one.get("focusHistoryID") == 0:
                    front = binary
            names = hushed([_known[app] for app in apps], pairs, front, open_players())
    except Exception:           # noqa: BLE001 - when in doubt everything sounds
        names = []
    if names != _last or again:
        words = ["0", KEY, "\n".join(names)] if names else ["-d", "0", KEY]
        try:
            done = subprocess.run(["pw-metadata", "-n", "default", *words], capture_output=True, timeout=3)
            _last = names if done.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            _last = None
    return names


def follow(load_state, entry_of) -> None:
    """Publish anew whenever another window comes to the front. Never returns."""
    wait = 1.0
    while True:
        try:
            with socket.socket(socket.AF_UNIX) as s:
                s.connect(str(hypr(".socket2.sock")))
                s.settimeout(300)
                wait = 1.0
                publish(load_state(), entry_of, again=True)
                while True:
                    try:
                        said = s.recv(65536)
                    except TimeoutError:
                        # PipeWire may have started anew and forgotten the list.
                        publish(load_state(), entry_of, again=True)
                        continue
                    if not said:
                        break
                    if re.search(rb"^(activewindowv2|openwindow|closewindow)>>", said, re.M):
                        publish(load_state(), entry_of)
        except OSError:
            pass
        time.sleep(wait)
        wait = min(wait * 2, 60)
