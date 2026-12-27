"""A reminder that is due: the card, the list, Do Not Disturb, and what an alarm plays."""
import json
import subprocess
import sys
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
NAME = "blackwall-remind-202612271200-1"


@pytest.fixture
def tools(tmp_path, monkeypatch):
    monkeypatch.setenv("BW_SETTINGS_DIR", str(tmp_path))
    loader = SourceFileLoader("tools_under_test", str(ROOT / "scripts/blackwall-tools"))
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    module.UNITS = tmp_path / "units"
    module.calls, module.quiet, module.unit_fails = [], "false", 0

    def run(*command, **_):
        command = [str(c) for c in command]
        module.calls.append(command)
        said = module.quiet if command[-1] == "dnd-state" else ""
        return SimpleNamespace(stdout=said, stderr="", returncode=module.unit_fails if command[0] == "systemd-run" else 0)
    module.run = run
    return module


def due(tools, way=None):
    for folder, text in (("reminders", "tea"), ("reminders-how", json.dumps(way) if way else "")):
        if text:
            (tools.STATE / folder).mkdir(parents=True, exist_ok=True)
            (tools.STATE / folder / NAME).write_text(text)
    tools.calls.clear()
    tools.ring(NAME)
    card = tools.STATE / "reminders-due" / NAME
    note = next(c for c in tools.calls if c[0] == "notify-send")
    return json.loads(card.read_text()) if card.exists() else None, note


def test_a_card_and_a_quiet_entry_in_the_list(tools):
    card, note = due(tools)
    assert card["about"] == "tea" and note[2] == "reminder" and "tea" in note
    assert not (tools.STATE / "reminders" / NAME).exists()


def test_do_not_disturb_leaves_only_the_entry(tools):
    tools.quiet = "true"
    card, note = due(tools)
    assert card is None and note[2] == "reminder"


def test_an_alarm_is_heard_in_do_not_disturb(tools):
    tools.quiet = "true"
    card, _ = due(tools, {"alarm": True, "sound": {"title": "x"}})
    assert card["alarm"] and card["sound"] == {"title": "x"}


def test_without_a_card_the_notification_shows_itself(tools):
    tools.unit_fails = 1
    _, note = due(tools)
    assert note[2] == "reminders" and note[4] == "critical", "swaync mutes only the name `reminder`"


def test_the_way_goes_with_the_reminder(tools):
    tools.set_reminder("20m tea", {"stay": False})
    name = next((tools.STATE / "reminders").iterdir()).name
    assert tools.how(name) == {"stay": False}
    tools.drop(name)
    assert tools.how(name) == {} and not list((tools.STATE / "reminders-how").iterdir())


def test_songs_by_link_or_uri():
    code = """
import sys; sys.path[:0] = [%r, %r]
from blackwall_settings.due import spotify_uri as s
i = "4uLU6hMCjMI75M1A2tKUQC"
assert s(f"https://open.spotify.com/track/{i}?si=x") == f"spotify:track:{i}"
assert s(f"https://open.spotify.com/intl-de/track/{i}") == f"spotify:track:{i}"
assert s(f"spotify:playlist:{i}") == f"spotify:playlist:{i}"
assert s("https://example.com/track/1; rm") == "" and s("") == ""
""" % (str(ROOT / "settings"), str(ROOT / "theme"))
    done = subprocess.run(["/usr/bin/python3", "-c", code], capture_output=True, text=True)
    if "No module named 'gi'" in done.stderr or "cannot open shared object" in done.stderr:
        pytest.skip("no GTK here")
    assert done.returncode == 0, done.stderr
