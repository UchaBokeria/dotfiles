"""The root helper that writes VPN settings: what it takes, and what it refuses."""
import io
import json
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "scripts/root/blackwall-net-save"

CONF = """# mine
[Interface]
Address = 10.0.0.2/24
PrivateKey = SECRET
PostUp = /root/mine

[Peer]
PublicKey = PUB
Endpoint = old.example:51820
"""


@pytest.fixture
def save(tmp_path, monkeypatch):
    loader = SourceFileLoader("net_save", str(SOURCE))
    module = module_from_spec(spec_from_loader("net_save", loader))
    loader.exec_module(module)
    real = module.Path
    monkeypatch.setattr(module, "Path", lambda p: tmp_path / str(p).lstrip("/") if str(p).startswith("/etc") else real(p))

    def go(argv, text):
        monkeypatch.setattr(module.sys, "stdin", io.StringIO(text if isinstance(text, str) else json.dumps(text)))
        return module.main(argv)
    (tmp_path / "etc/wireguard").mkdir(parents=True)
    (tmp_path / "etc/wireguard/wg0.conf").write_text(CONF)
    (tmp_path / "etc/openfortivpn").mkdir()
    go.root = tmp_path / "etc"
    return go


def test_forti_writes_changes_and_removes(save):
    file = save.root / "openfortivpn/config"
    file.write_text("# note\nhost = a.example\nrealm = x\npassword = old\npppd-plugin = /keep\n")
    save(["forti"], {"host": "b.example", "realm": "", "password": "", "port": "10443"})
    assert file.read_text() == "# note\nhost = b.example\npassword = old\npppd-plugin = /keep\nport = 10443\n"
    assert file.stat().st_mode & 0o077 == 0


def test_a_password_line_before_the_values_is_skipped(save):
    save(["forti"], 'typed password\n{"host": "b.example"}\n')
    assert (save.root / "openfortivpn/config").read_text() == "host = b.example\n"


def test_wireguard_keeps_everything_else_and_the_right_section(save):
    save(["wg", "wg0"], {"DNS": "1.1.1.1", "Endpoint": "[2001:db8::1]:51820", "PersistentKeepalive": "25"})
    text = (save.root / "wireguard/wg0.conf").read_text()
    interface, peer = text.split("[Peer]")
    assert "DNS = 1.1.1.1" in interface and "PostUp = /root/mine" in interface and "PrivateKey = SECRET" in interface
    assert "Endpoint = [2001:db8::1]:51820" in peer and "PersistentKeepalive = 25" in peer and "old.example" not in text


@pytest.mark.parametrize("argv, given", [
    (["forti"], {"pppd-plugin": "/tmp/x.so"}),
    (["forti"], {"host": "a\npppd-plugin = /tmp/x"}),
    (["forti"], {"password": "a\nb"}),
    (["forti"], {"port": "70000"}),
    (["forti"], {"persistent": 5}),
    (["forti"], {"trusted-cert": "zz"}),
    (["forti", "x"], {"host": "a"}),
    (["wg", "wg0"], {"PostUp": "touch /x"}),
    (["wg", "wg0"], {"PrivateKey": "x"}),
    (["wg", "wg0"], {"Endpoint": "a b:1"}),
    (["wg", "wg0"], {"AllowedIPs": "10.0.0.0/24\n[Interface]"}),
    (["wg", "wg0"], {"AllowedIPs": "fe80::1%x\nPostUp = touch /x"}),
    (["wg", "wg0"], {"Address": "fe80::1%x\nPostUp = touch /x"}),
    (["wg", "wg0"], {"Address": "10.0.0.1/24\n"}),
    (["wg", "wg0"], {"Address": "fe80::1%eth0"}),
    (["wg", "wg0"], {"Endpoint": "[fe80::1%x\nPostUp = touch /x]:1"}),
    (["wg", "wg0"], {"Endpoint": "[::1\r]:1"}),
    (["wg", "wg0"], {"DNS": "1.1.1.1\n"}),
    (["wg", "wg0"], {"MTU": "1400\n"}),
    (["wg", "wg0"], {"MTU": "\u0661\u0664\u0660\u0660"}),
    (["forti"], {"host": "a.example\n"}),
    (["wg", "../wg0"], {"DNS": "1.1.1.1"}),
    (["wg", "none"], {"DNS": "1.1.1.1"}),
    ([], {}),
    (["forti"], "[]"),
    (["forti"], ""),
])
def test_refuses(save, argv, given):
    before = (save.root / "wireguard/wg0.conf").read_text()
    with pytest.raises(SystemExit):
        save(argv, given)
    assert (save.root / "wireguard/wg0.conf").read_text() == before
    assert not (save.root / "openfortivpn/config").exists()


def test_peer_settings_need_exactly_one_peer(save):
    file = save.root / "wireguard/wg0.conf"
    file.write_text(CONF + "\n[Peer]\nPublicKey = TWO\n")
    with pytest.raises(SystemExit):
        save(["wg", "wg0"], {"Endpoint": "a.example:1"})
