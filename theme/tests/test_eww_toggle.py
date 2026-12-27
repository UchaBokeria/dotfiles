"""The panel toggle, against a stand-in eww that can refuse to answer."""
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "eww" / "scripts" / "toggle"
EWW = """#!/bin/bash
cd "$STATE"
case "$1" in
  active-windows) n=$(cat deaf 2>/dev/null || echo 0); ((n > 0)) && { echo $((n-1)) > deaf; exit 1; }
                  for w in open/*; do [ -e "$w" ] && echo "${w#open/}: ${w#open/}"; done; exit 0;;
  open) [ -e hang ] && exec sleep 300; touch "open/$2";; close) rm -f "open/$2";; close-all) rm -f open/*;;
esac
"""


@pytest.fixture
def toggle(tmp_path):
    (tmp_path / "bin").mkdir()
    (tmp_path / "open").mkdir()
    for name, text in {"eww": EWW, "hyprctl": '#!/bin/bash\n[ "$1" = layers ] && [ -e "$STATE/drawn" ] && echo "namespace: eww_ios"\nexit 0\n', "pkill": '#!/bin/bash\necho x >> "$STATE/killed"; rm -f "$STATE/drawn" "$STATE/hang"\n'}.items():
        (tmp_path / "bin" / name).write_text(text)
        (tmp_path / "bin" / name).chmod(0o755)
    env = {"PATH": f"{tmp_path}/bin:{os.environ['PATH']}", "STATE": str(tmp_path),
           "XDG_RUNTIME_DIR": str(tmp_path), "HOME": str(tmp_path)}

    def run(name):
        subprocess.run([SCRIPT, name], env=env, check=True, timeout=20)
        return sorted(p.name for p in (tmp_path / "open").iterdir())
    run.state = tmp_path
    return run


def test_opens_closes_and_shows_one_panel(toggle):
    assert toggle("network") == ["network"]
    assert toggle("audio") == ["audio"]
    assert toggle("audio") == []


def test_a_silent_eww_does_not_turn_close_into_open(toggle):
    toggle("network")
    (toggle.state / "deaf").write_text("2")
    assert toggle("network") == []


def test_an_open_that_hangs_does_not_block_the_next_click(toggle):
    """2026-12-27: it kept the lock, and the panel could not be closed again."""
    (toggle.state / "hang").touch()
    assert toggle("network") == ["network"]         # given up, eww started again, opened
    assert toggle("network") == []


def test_a_panel_eww_forgot_is_taken_away(toggle):
    (toggle.state / "drawn").touch()
    assert toggle("network") == []
    assert not (toggle.state / "drawn").exists()
