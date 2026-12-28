"""A click on the song leads to the window that plays it."""
import json
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/blackwall-media-focus"
HIDDEN = {"address": "special:f1", "type": "special", "name": "special:f1"}     # Hyprland gives these no id


def window(address, name, pid, title="", order=0, workspace=HIDDEN):
    return {"address": address, "class": name, "initialClass": name, "title": title, "pid": pid, "focusHistoryID": order, "workspace": workspace}


def click(tmp_path, players, windows, pids=None):
    """`players`: name -> state. Returns the address that got the focus, or what was said."""
    (tmp_path / "clients").write_text(json.dumps(windows))
    log = tmp_path / "log"
    log.write_text("")
    states = "\n".join(f'    {name}) echo {state} ;;' for name, state in players.items())
    known = "\n".join(f'    *{name}) echo "u {pid}" ;;' for name, pid in (pids or {}).items())
    for name, body in {
        "playerctl": f'if [ "$1" = -l ]; then printf "%s\\n" {" ".join(players)}; else case "$2" in\n{states}\nesac; fi',
        "busctl": f'case "$*" in\n{known}\n    *) exit 1 ;;\nesac',
        "hyprctl": f'if [ "$1" = clients ]; then cat {tmp_path}/clients; else echo "$2" >> {log}; fi',
        "notify-send": f'echo "$*" >> {log}',
    }.items():
        (tmp_path / name).write_text("#!/bin/sh\n" + body + "\n")
        (tmp_path / name).chmod(0o755)
    subprocess.run(["bash", SCRIPT], env=dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}"), timeout=20, check=True)
    return log.read_text().strip()


def test_spotify_on_a_hidden_workspace_is_found(tmp_path):
    windows = [window("0x1", "google-chrome", 0, "Spotify - Web Player"), window("0x2", "Spotify", 0, "Breath")]
    assert "address:0x2" in click(tmp_path, {"chromium.instance1": "Stopped", "spotify": "Playing"}, windows)


def test_the_process_says_whose_player_it_is(tmp_path):
    me = os.getpid()
    windows = [window("0x1", "google-chrome", 0), window("0x2", "WhatsApp Desktop", me)]
    assert "address:0x2" in click(tmp_path, {"chromium.instance9": "Paused"}, windows, {"chromium.instance9": me})


def test_no_window_is_said_and_a_stopped_player_is_not_one(tmp_path):
    assert "no window found" in click(tmp_path, {"spotify": "Paused"}, [window("0x1", "kitty", 0)])
    assert click(tmp_path, {"chromium.instance1": "Stopped"}, [window("0x1", "google-chrome", 0)]) == ""
