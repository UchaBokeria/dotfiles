"""The root helper runs without a password, so it must refuse everything else."""
import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parents[2] / "scripts"


def load(path, name):
    spec = importlib.util.spec_from_loader(name, SourceFileLoader(name, str(path)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


helper = load(SCRIPTS / "root/blackwall-net-helper", "net_helper")
vpn = load(SCRIPTS / "blackwall-vpn", "blackwall_vpn")


@pytest.fixture
def ran(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(helper, "run", lambda *a: calls.append(a) or (0, "", ""))
    monkeypatch.setattr(helper, "CONFIGS", tmp_path)
    (tmp_path / "duet.conf").write_text("[Interface]")
    return calls


@pytest.mark.parametrize("argv", [
    [], ["wg-up"], ["wg-up", "../duet"], ["wg-up", "-h"], ["wg-up", "other"], ["wg-up", "duet", "x"],
    ["ts-switch", "--help"], ["ts-switch", "b2f6;id"], ["ts-dns", "--ssh"], ["ts-exit", "--ssh=true"],
    ["ts-exit", "host.example"], ["ts-operator"], ["ts-up", "--ssh"], ["sh"]])
def test_refused(ran, argv):
    assert helper.main(argv) == 2
    assert ran == []


@pytest.mark.parametrize("argv, command", [
    (["wg-up", "duet"], ("wg-quick", "up", "duet")),
    (["ts-switch", "b2f6"], ("tailscale", "switch", "b2f6")),
    (["ts-dns", "off"], ("tailscale", "set", "--accept-dns=false")),
    (["ts-exit", "none"], ("tailscale", "set", "--exit-node=", "--exit-node-allow-lan-access=true"))])
def test_allowed(ran, argv, command):
    assert helper.main(argv) == 0
    assert ran == [command]


def test_names_and_no_keys_from_a_config(tmp_path, monkeypatch):
    monkeypatch.setattr(helper, "CONFIGS", tmp_path)
    (tmp_path / "hub.conf").write_text(
        "[Interface]\nPrivateKey = SECRET\nAddress = 10.0.0.1/24\nListenPort = 51820\n"
        "[Peer]\n# phone\nPublicKey = AAA\nPresharedKey = SECRET\n"
        "# Hall PC peer, added 2026\n[Peer]\nPublicKey = BBB\n[Peer]\nPublicKey = CCC\n")
    info, names = helper.read_config("hub")
    assert info == {"address": "10.0.0.1/24", "port": "51820"}
    assert names == {"AAA": "phone", "BBB": "Hall PC", "CCC": ""}


@pytest.mark.parametrize("text, found", [
    ("10.99.0.3/32", "10.99.0.3"), ("fd00::1/128,10.0.0.1/32", "fd00::1"), ("", ""), ("(none)", ""),
    ("1.2.3.4;reboot", ""), ("$(id)", "")])
def test_only_addresses_reach_a_command(text, found):
    assert vpn.address(text) == found


def test_a_note_inside_the_interface_names_no_machine(tmp_path, monkeypatch):
    monkeypatch.setattr(helper, "CONFIGS", tmp_path)
    (tmp_path / "hub.conf").write_text("[Interface]\n# why this rule\nPostUp = x\nAddress = 10.0.0.2/32\n\n[Peer]\nPublicKey = KEY=\n")
    assert helper.read_config("hub") == ({"address": "10.0.0.2/32", "port": ""}, {"KEY=": ""})
