"""blackwall-face edits the files that decide who becomes root."""
import ctypes as C
import getpass
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/blackwall-face"
SUDO = "#%PAM-1.0\nauth\t\tinclude\t\tsystem-auth\naccount\t\tinclude\t\tsystem-auth\n"
HOWDY = """[core]
abort_if_ssh = true
abort_if_lid_closed = true
[video]
device_path = /dev/v4l/by-path/x
dark_threshold = 60
[rubberstamps]
enabled = true
stamp_rules =
\tnod\t\t5s\t\tfailsafe     min_distance=12
"""
LOCK = "# hyprlock\n\nauth        include     login\n"
POLKIT = "#%PAM-1.0\n\nauth       include      system-auth\naccount    include      system-auth\n"


def run(tmp, *args, camera="/dev/v4l/by-path/x"):
    env = dict(os.environ, BLACKWALL_FACE_CAMERA=camera, BLACKWALL_PAM_DIR=str(tmp / "etc"), BLACKWALL_PAM_VENDOR=str(tmp / "lib"),
               BLACKWALL_FACE_ROOT="", BLACKWALL_HOWDY_CONFIG=str(tmp / "config.ini"), USER="me",
               BLACKWALL_HOWDY_MODELS=str(tmp / "models"), BLACKWALL_FACE_OWNER=str(os.getuid()),
               BLACKWALL_FACE_CONFIRM=str(tmp / "face-confirm"))
    return subprocess.run([SCRIPT, *args], env=env, capture_output=True, text=True)


def files(tmp):
    (tmp / "etc").mkdir()
    (tmp / "lib").mkdir()
    (tmp / "etc/sudo").write_text(SUDO)
    (tmp / "etc/hyprlock").write_text(LOCK)
    (tmp / "lib/polkit-1").write_text(POLKIT)
    (tmp / "config.ini").write_text(HOWDY)
    (tmp / "models").mkdir()
    (tmp / "models/me.dat").write_text("[]")
    (tmp / "face-confirm").write_bytes((SCRIPT.parent / "root/blackwall-face-confirm").read_bytes())


def test_on_puts_the_face_first_and_keeps_the_password(tmp_path):
    files(tmp_path)
    assert run(tmp_path, "on").returncode == 0
    for name, before in (("sudo", SUDO), ("hyprlock", LOCK)):
        text = (tmp_path / "etc" / name).read_text()
        rules = [l for l in text.splitlines() if l and not l.startswith("#")]
        kept = [l for l in before.splitlines() if l and not l.startswith("#")]
        assert "pam_howdy.so" in rules[0] and rules[-len(kept):] == kept
        # For sudo the face alone decides nothing: a yes only leads to the window.
        if name == "sudo":
            assert "[success=ignore default=1]" in rules[0]
            assert "[success=done default=ignore]" in rules[1] and rules[1].endswith("face-confirm")
        assert len(rules) == len(kept) + (2 if name == "sudo" else 3)
        assert text.splitlines()[0] == before.splitlines()[0]
    assert not (tmp_path / "etc/polkit-1").exists()
    assert run(tmp_path, "status").stdout == "on\n"
    # In a dark room the lit face sits in a black picture; howdy's own 60 dropped every one.
    assert "dark_threshold = 92\n" in (tmp_path / "config.ini").read_text()


@pytest.mark.parametrize("camera", ["/dev/v4l/by-path/the-infrared-one", ""])
def test_an_ordinary_camera_or_none_is_refused_and_an_older_rule_goes(tmp_path, camera):
    files(tmp_path)
    assert run(tmp_path, "on").returncode == 0
    said = run(tmp_path, "on", camera=camera)
    assert said.returncode and "infrared camera" in said.stderr
    assert "howdy" not in (tmp_path / "etc/hyprlock").read_text()


def test_setup_chooses_the_infrared_camera_before_it_learns_a_face():
    setup = SCRIPT.read_text().split("    setup)")[1].split(";;")[0]
    assert setup.index("configure") < setup.index(" add") < setup.index("switch_on")


def answer(folder, service, password):
    """What PAM really says to this password."""
    class Reply(C.Structure):
        _fields_ = [("text", C.c_void_p), ("code", C.c_int)]
    talk = C.CFUNCTYPE(C.c_int, C.c_int, C.c_void_p, C.POINTER(C.c_void_p), C.c_void_p)

    class Conv(C.Structure):
        _fields_ = [("talk", talk), ("data", C.c_void_p)]
    pam, libc = C.CDLL("libpam.so.0"), C.CDLL(None)
    libc.strdup.restype = libc.calloc.restype = C.c_void_p

    def reply(many, _asked, out, _data):
        room = libc.calloc(many, C.sizeof(Reply))
        Reply.from_address(room).text = libc.strdup(password)
        out[0] = room
        return 0
    conv, handle = Conv(talk(reply), None), C.c_void_p()
    if not hasattr(pam, "pam_start_confdir"):
        pytest.skip("an old PAM")
    assert pam.pam_start_confdir(service.encode(), getpass.getuser().encode(), C.byref(conv), str(folder).encode(), C.byref(handle)) == 0
    said = pam.pam_authenticate(handle, 0)
    pam.pam_end(handle, said)
    return said


def test_only_an_empty_enter_ends_before_the_password_check(tmp_path):
    if not Path("/usr/lib/security/pam_exec.so").exists():
        pytest.skip("no PAM modules here")
    files(tmp_path)
    run(tmp_path, "on")
    rules = [l for l in (tmp_path / "etc/hyprlock").read_text().splitlines() if "pam_exec" in l or "pam_deny" in l]
    assert len(rules) == 2
    # PAM_CRED_INSUFFICIENT stands in for the password check that follows.
    end = "auth required pam_debug.so auth=cred_insufficient\n"
    (tmp_path / "etc/again").write_text("\n".join(rules) + "\n" + end)
    (tmp_path / "etc/broken").write_text("\n".join(rules).replace("/usr/bin/cmp", "/nowhere/cmp") + "\n" + end)
    assert answer(tmp_path / "etc", "again", b"") == 7
    for typed in (b"a", b" ", b"12 34", "გასაღები".encode(), b"^$", b"\xff"):
        assert answer(tmp_path / "etc", "again", typed) == 8, typed
    for typed in (b"", b"a"):
        assert answer(tmp_path / "etc", "broken", typed) == 8


def test_twice_on_is_one_line_and_off_restores(tmp_path):
    files(tmp_path)
    run(tmp_path, "on"), run(tmp_path, "on")
    assert (tmp_path / "etc/sudo").read_text().count("pam_howdy") == 1
    assert run(tmp_path, "off").returncode == 0
    assert (tmp_path / "etc/sudo").read_text() == SUDO
    assert (tmp_path / "etc/hyprlock").read_text() == LOCK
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


def test_an_older_line_without_the_window_is_replaced(tmp_path):
    files(tmp_path)
    (tmp_path / "etc/sudo").write_text(SUDO.replace("auth\t", "auth sufficient pam_howdy.so\nauth\t", 1))
    assert run(tmp_path, "on").returncode == 0
    text = (tmp_path / "etc/sudo").read_text()
    assert "sufficient" not in text and text.count("pam_howdy") == text.count("face-confirm") == 1


def test_the_command_is_shown_whole_or_not_at_all(monkeypatch):
    from importlib.machinery import SourceFileLoader
    from importlib.util import module_from_spec, spec_from_loader
    loader = SourceFileLoader("face_confirm", str(SCRIPT.parent / "root/blackwall-face-confirm"))
    c = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(c)
    for parts, shown in (([b"/usr/bin/sudoedit", b"/etc/sudoers"], "sudoedit /etc/sudoers"),
                         ([b"harmless", b"id"], ""), ([], ""),
                         ([b"sudo", b"sh", b"-c", b"rm x\n  y"], "sudo sh -c 'rm x\u2423  y'"),
                         ([b"sudo", b"a" * 700], "")):
        monkeypatch.setattr(c.Path, "read_bytes", lambda self, parts=parts: b"\0".join(parts) + b"\0")
        assert c.command_of(1) == shown
