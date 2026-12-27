"""blackwall-face edits the files that decide who becomes root."""
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/blackwall-face"
SUDO = "#%PAM-1.0\nauth\t\tinclude\t\tsystem-auth\naccount\t\tinclude\t\tsystem-auth\n"
POLKIT = "#%PAM-1.0\n\nauth       include      system-auth\naccount    include      system-auth\n"


def run(tmp, *args):
    env = dict(os.environ, BLACKWALL_PAM_DIR=str(tmp / "etc"), BLACKWALL_PAM_VENDOR=str(tmp / "lib"),
               BLACKWALL_FACE_ROOT="")
    return subprocess.run([SCRIPT, *args], env=env, capture_output=True, text=True)


def files(tmp):
    (tmp / "etc").mkdir()
    (tmp / "lib").mkdir()
    (tmp / "etc/sudo").write_text(SUDO)
    (tmp / "lib/polkit-1").write_text(POLKIT)


def test_on_puts_the_face_first_and_keeps_the_password(tmp_path):
    files(tmp_path)
    assert run(tmp_path, "on").returncode == 0
    for name, before in (("sudo", SUDO), ("polkit-1", POLKIT)):
        text = (tmp_path / "etc" / name).read_text()
        rules = [l for l in text.splitlines() if l and not l.startswith("#")]
        assert rules[0].split() == ["auth", "sufficient", "pam_howdy.so"]
        assert rules[1:] == [l for l in before.splitlines() if l and not l.startswith("#")]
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
