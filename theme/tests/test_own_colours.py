"""The owner's colours win over the wallpaper's until a new theme is chosen."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "theme"))
from blackwall_theme import own  # noqa: E402
from blackwall_theme.palette import BUILTIN, _from_mapping  # noqa: E402
from blackwall_theme.tokens import build  # noqa: E402

PLAIN = _from_mapping(BUILTIN, "test")


@pytest.fixture
def keep(tmp_path, monkeypatch):
    monkeypatch.setenv("BW_SETTINGS_DIR", str(tmp_path))

    def put(**colours):
        (tmp_path / "settings.json").write_text(json.dumps({"text": {"size": 110}, "colours": colours}))
        return tmp_path / "settings.json"
    return put


def themed():
    return build(own.apply(PLAIN, own.chosen()))


def test_they_count_only_while_switched_on(keep):
    keep(accent="#ff8800")
    assert own.chosen() == {} and themed().accent == build(PLAIN).accent
    keep(own=True, accent="#ff8800", text="nonsense")
    assert themed().accent.hex6.lower() == "#ff8800" and themed().fg == build(PLAIN).fg


def test_an_own_red_leaves_the_accent_alone(keep):
    keep(own=True, red="#ff4040")
    t = themed()
    assert t.palette.ansi[1].hex6.lower() == t.palette.ansi[9].hex6.lower() == "#ff4040"
    assert t.accent == build(PLAIN).accent


def test_grey_is_kept_and_an_odd_red_too(keep):
    keep(own=True, accent="#b0b0b0", red="#66ccff")
    t = themed()
    assert t.accent.hex6.lower() == "#b0b0b0" and t.palette.ansi[1].hex6.lower() == "#66ccff"


def test_nothing_becomes_unreadable(keep):
    keep(own=True, accent="#0a0a30", background="#ffffff", text="#222222", blue="#000060")
    t = themed()
    assert t.bg.luminance < 0.05 and t.fg.contrast(t.bg) >= 7
    assert t.accent.contrast(t.bg) >= 3 and t.palette.ansi[4].contrast(t.bg) >= 4.4


def test_a_new_theme_switches_them_off_and_keeps_them(keep):
    file = keep(own=True, accent="#ff8800")
    own.give_way()
    kept = json.loads(file.read_text())
    assert kept == {"text": {"size": 110}, "colours": {"accent": "#ff8800"}} and own.chosen() == {}
    own.give_way()                                                      # nothing to do is fine too


@pytest.mark.parametrize("args, still", [(["--colours"], True), ([], True), (["IMAGE"], False)])
def test_setwall_knows_a_new_theme_from_the_same_one(keep, tmp_path, args, still):
    """With every program it calls replaced: only who is told what counts here."""
    file = keep(own=True, accent="#ff8800")
    home, tools = tmp_path / "home", tmp_path / "bin"
    dots = home / ".config/.dotfiles/blackwall"
    for folder in (home / ".cache", tools, dots / "theme", dots / "scripts", dots / "eww/scripts"):
        folder.mkdir(parents=True)
    image = home / "a.jpg"
    image.write_text("x")
    (home / ".cache/last_wallpaper").write_text(str(image))
    for name in ("awww", "awww-daemon", "eww", "wallust", "hyprctl", "waybar", "pkill", "pgrep", "systemctl", "makoctl", "swaync-client", "thunar", "kitty",
                 "tmux", "gsettings", "spicetify", "setsid"):
        (tools / name).write_text(f'#!/bin/sh\necho {name} >> "{tmp_path}/called"\n')
        (tools / name).chmod(0o755)
    for path in ("scripts/blackwall-newtab", "scripts/blackwall-lockpaper", "scripts/blackwall-power", "eww/scripts/reload"):
        (dots / path).write_text("#!/bin/sh\n")
        (dots / path).chmod(0o755)
    (dots / "theme/blackwall-theme").write_text(f'#!/bin/sh\n[ "$1" = --new-theme ] && exec {sys.executable} {ROOT}/theme/blackwall-theme --new-theme\nexit 0\n')
    (dots / "theme/blackwall-theme").chmod(0o755)
    done = subprocess.run(["bash", str(ROOT / "scripts/setwall"), *[str(image) if a == "IMAGE" else a for a in args]], timeout=20, capture_output=True, text=True,
                          env={"HOME": str(home), "PATH": f"{tools}:{os.environ['PATH']}", "BW_SETTINGS_DIR": str(tmp_path)})
    assert done.returncode == 0, done.stderr
    assert bool(json.loads(file.read_text())["colours"].get("own")) is still
    called = (tmp_path / "called").read_text().split()
    assert ("wallust" in called) is (args != ["--colours"])              # only the colours: the picture is left alone
    assert "setsid" in called                                           # the bar starts again either way

