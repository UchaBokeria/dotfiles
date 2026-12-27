"""Things that used to go stale: hyprctl's address and the account in use."""
import os
import socket
import subprocess
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def vpn():
    loader = SourceFileLoader("bw_vpn_live", str(SCRIPTS / "blackwall-vpn"))
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def test_hyprctl_finds_the_running_hyprland(tmp_path):
    for name, pid in (("dead", 2 ** 22 + 1), ("alive", os.getpid())):
        folder = tmp_path / "hypr" / name
        folder.mkdir(parents=True)
        socket.socket(socket.AF_UNIX).bind(str(folder / ".socket.sock"))
        (folder / "hyprland.lock").write_text(f"{pid}\nwayland-1\n")
    fake = tmp_path / "hyprctl"
    fake.write_text((SCRIPTS / "hyprctl").read_text().replace(
        'exec /usr/bin/hyprctl "$@"', 'echo "$HYPRLAND_INSTANCE_SIGNATURE"'))
    for known in ({}, {"HYPRLAND_INSTANCE_SIGNATURE": "gone"}, {"HYPRLAND_INSTANCE_SIGNATURE": "alive"}):
        env = {"PATH": os.environ["PATH"], "XDG_RUNTIME_DIR": str(tmp_path), **known}
        assert subprocess.run(["sh", fake], env=env, capture_output=True, text=True).stdout == "alive\n"


def test_the_account_in_use_is_seen_in_both_spellings(monkeypatch):
    v = vpn()
    for mark in ("*", " (in use)"):
        table = f"ID    Tailnet             Account\n1c74  one@example.com     me@example.com{mark}\n2d85  two.example.com  me@example.com\n"
        monkeypatch.setattr(v, "tailscale", lambda *a, table=table, **k: (0, table, ""))
        found = v.ts_profiles()
        assert [(p["id"], p["active"], p["account"]) for p in found] == [
            ("1c74", True, "me@example.com"), ("2d85", False, "me@example.com")]


def test_cancel_returns_to_the_account_before(monkeypatch, tmp_path):
    v, calls = vpn(), []
    monkeypatch.setattr(v, "SIGN_IN", tmp_path / "ts-sign-in")
    monkeypatch.setattr(v, "eww", lambda **k: None)
    monkeypatch.setattr(v, "push_status", lambda: None)
    monkeypatch.setattr(v, "tailscale", lambda *a, **k: calls.append(a) or (0, "", ""))
    v.SIGN_IN.write_text("123 1c74")
    v.ts_cancel()
    assert calls == [("ts-switch", "1c74")] and not v.SIGN_IN.exists()
