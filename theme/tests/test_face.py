"""blackwall-face edits the files that decide who becomes root."""
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/blackwall-face"
SUDO = "#%PAM-1.0\nauth\t\tinclude\t\tsystem-auth\naccount\t\tinclude\t\tsystem-auth\n"
HOWDY = """[core]
abort_if_ssh = true
abort_if_lid_closed = true
[video]
device_path = /dev/v4l/by-path/x
[rubberstamps]
enabled = true
stamp_rules =
\tnod\t\t5s\t\tfailsafe     min_distance=12
"""
POLKIT = "#%PAM-1.0\n\nauth       include      system-auth\naccount    include      system-auth\n"


def run(tmp, *args):
    env = dict(os.environ, BLACKWALL_PAM_DIR=str(tmp / "etc"), BLACKWALL_PAM_VENDOR=str(tmp / "lib"),
               BLACKWALL_FACE_ROOT="", BLACKWALL_HOWDY_CONFIG=str(tmp / "config.ini"), USER="me",
               BLACKWALL_HOWDY_MODELS=str(tmp / "models"), BLACKWALL_FACE_OWNER=str(os.getuid()),
               BLACKWALL_FACE_CONFIRM=str(tmp / "face-confirm"))
    return subprocess.run([SCRIPT, *args], env=env, capture_output=True, text=True)


def files(tmp):
    (tmp / "etc").mkdir()
    (tmp / "lib").mkdir()
    (tmp / "etc/sudo").write_text(SUDO)
    (tmp / "lib/polkit-1").write_text(POLKIT)
    (tmp / "config.ini").write_text(HOWDY)
    (tmp / "models").mkdir()
    (tmp / "models/me.dat").write_text("[]")
    (tmp / "face-confirm").write_bytes((SCRIPT.parent / "root/blackwall-face-confirm").read_bytes())


def test_on_puts_the_face_first_and_keeps_the_password(tmp_path):
    files(tmp_path)
    assert run(tmp_path, "on").returncode == 0
    for name, before in (("sudo", SUDO), ("polkit-1", POLKIT)):
        text = (tmp_path / "etc" / name).read_text()
        rules = [l for l in text.splitlines() if l and not l.startswith("#")]
        kept = [l for l in before.splitlines() if l and not l.startswith("#")]
        assert "pam_howdy.so" in rules[0] and rules[-len(kept):] == kept
        # For sudo the face alone decides nothing: a yes only leads to the window.
        if name == "sudo":
            assert "[success=ignore default=1]" in rules[0]
            assert "[success=done default=ignore]" in rules[1] and rules[1].endswith("face-confirm")
        assert len(rules) == len(kept) + (2 if name == "sudo" else 1)
        assert text.startswith("#%PAM-1.0")
    assert run(tmp_path, "status").stdout == "on\n"


def test_twice_on_is_one_line_and_off_restores(tmp_path):
    files(tmp_path)
    run(tmp_path, "on"), run(tmp_path, "on")
    assert (tmp_path / "etc/sudo").read_text().count("pam_howdy") == 1
    assert run(tmp_path, "off").returncode == 0
    assert (tmp_path / "etc/sudo").read_text() == SUDO
    assert (tmp_path / "etc/polkit-1").read_text() == POLKIT
    assert run(tmp_path, "status").stdout == "off\n"


def test_stays_off_when_a_safeguard_is_missing(tmp_path):
    files(tmp_path)
    good = (tmp_path / "config.ini").read_text()
    for a, b in (("abort_if_ssh = true", ""), ("abort_if_lid_closed = true", "abort_if_lid_closed = false"),
                 ("enabled = true", "enabled = false"), ("nod", "hotkey"), ("failsafe", "faildeadly"),
                 ("/dev/v4l/by-path/x", "none")):
        (tmp_path / "config.ini").write_text(good.replace(a, b))
        assert run(tmp_path, "on").returncode == 1, a
        assert (tmp_path / "etc/sudo").read_text() == SUDO
    (tmp_path / "config.ini").write_text(good)
    (tmp_path / "models/me.dat").unlink()
    assert run(tmp_path, "on").returncode == 1
    assert run(tmp_path, "status").stdout == "off\n"
