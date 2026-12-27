"""blackwall-paste: which terminal, which machine."""
import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "blackwall-paste"
loader = importlib.machinery.SourceFileLoader("blackwall_paste", str(SCRIPT))
paste = importlib.util.module_from_spec(importlib.util.spec_from_loader("blackwall_paste", loader))
loader.exec_module(paste)


@pytest.mark.parametrize("argv, want", [
    (["ssh", "blackwall"], ["blackwall"]),
    (["/usr/bin/ssh", "-t", "g14", "tmux attach"], ["g14"]),
    (["ssh", "-tt", "-p", "2222", "me@host"], ["-p", "2222", "me@host"]),
    (["ssh", "-p2222", "-L", "80:x:80", "host"], ["-p", "2222", "host"]),
    (["ssh", "-vi", "key", "-J", "hop", "host", "-x"], ["-i", "key", "-J", "hop", "host"]),
    (["kitten", "ssh", "host"], ["host"]),
    (["ssh"], None), (["fish"], None), (["ssh-agent", "x"], None), ([], None),
])
def test_ssh_target(argv, want):
    assert paste.ssh_target(argv) == want


def osw(i, focused, last=False):
    return {"is_focused": focused, "last_focused": last, "tabs": [
        {"is_active": False, "windows": [{"id": i * 10, "is_active": True}]},
        {"is_active": True, "windows": [{"id": i * 10 + 1, "is_active": False}, {"id": i * 10 + 2, "is_active": True}]}]}


def test_only_the_focused_terminal_counts():
    assert paste.focused_window([osw(1, False), osw(2, True), osw(3, False)])["id"] == 22
    assert paste.focused_window([osw(1, False), osw(2, False, last=True)])["id"] == 22
    assert paste.focused_window([osw(1, False)]) is None


def test_target_is_fixed_before_the_upload(monkeypatch):
    """Focus moves to another terminal while the image uploads."""
    order = []
    listing = [[osw(1, True), osw(2, False)]]
    def out(*cmd, **kw):
        if cmd[0] == "hyprctl": return '{"pid": 7}'
        if "ls" in cmd: order.append("ls"); return paste.json.dumps(listing[0])
        return ""
    monkeypatch.setattr(paste, "out", out)
    monkeypatch.setattr(paste, "clipboard", lambda: ("files", [("a.png", b"x")]))
    monkeypatch.setattr(paste, "remote_of", lambda w: ["host"])
    monkeypatch.setattr(paste, "notify", lambda t: None)
    def deliver(files, remote):
        order.append("upload"); listing[0] = [osw(1, False), osw(2, True)]; return ["/r/a.png"]
    monkeypatch.setattr(paste, "deliver", deliver)
    sent = []
    monkeypatch.setattr(paste.subprocess, "run", lambda cmd, **kw: sent.append((cmd, kw)) or type("R", (), {"returncode": 0}))
    paste.main()
    assert order == ["ls", "upload"]
    assert "id:12" in sent[0][0] and "unix:@mykitty-7" in sent[0][0] and sent[0][1]["input"] == b"/r/a.png"


@pytest.mark.parametrize("name", [".ssh/id_ed25519", ".env", "link"])
def test_hidden_files_are_never_sent(tmp_path, name):
    (tmp_path / ".ssh").mkdir(); (tmp_path / ".ssh/id_ed25519").write_text("k"); (tmp_path / ".env").write_text("k")
    (tmp_path / "link").symlink_to(tmp_path / ".ssh/id_ed25519")
    with pytest.raises(paste.Problem):
        paste.check_shareable(tmp_path / name)
    with pytest.raises(paste.Problem):
        paste.check_shareable(Path("/etc/hostname"))
    (tmp_path / "photo.png").write_text("x"); paste.check_shareable(tmp_path / "photo.png")


@pytest.mark.parametrize("answer, ok", [
    (b"PATH=/home/u/clipboard/a.png\n", True), (b"motd\nPATH=/home/u/clipboard/a.png\n", True),
    (b"PATH=/home/u/clipboard/a.png; rm x\n", False), (b"PATH=/tmp/\x1b[201~evil/clipboard/a.png\n", False),
    (b"PATH=/home/u/clipboard/b.png\n", False)])
def test_only_the_expected_path_is_typed(monkeypatch, answer, ok):
    monkeypatch.setattr(paste.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": answer, "stderr": b""}))
    if ok:
        assert paste.deliver([("a.png", b"x")], ["h"]) == ["/home/u/clipboard/a.png"]
    else:
        with pytest.raises(paste.Problem):
            paste.deliver([("a.png", b"x")], ["h"])
