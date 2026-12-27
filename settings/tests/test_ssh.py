"""The SSH tab: ~/.ssh/config keeps everything it had, and nothing gets in that runs a program."""
import subprocess
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
CONFIG = """# mine
Match originalhost lap exec "true"
  HostName 192.168.1.5

# the laptop
Host lap
  HostName lap.example
  ForwardAgent yes

Host old other
  # Title: Old one
  HostName 1.2.3.4
  User root

# for all
Host *
  ServerAliveInterval 20
"""


def load(name: str):
    loader = SourceFileLoader(name.replace("-", "_"), str(SCRIPTS / name))
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


@pytest.fixture
def ssh(tmp_path, monkeypatch):
    module = load("blackwall-ssh")
    monkeypatch.setattr(module, "CONFIG", tmp_path / "config")
    module.CONFIG.write_text(CONFIG)
    monkeypatch.setattr(module, "forget", lambda account: None)
    return module


def test_read(ssh):
    assert [(s["alias"], s["title"], s["host"], s["user"]) for s in ssh.servers()] == [
        ("lap", "", "lap.example", ""), ("old", "Old one", "1.2.3.4", "root")]


def test_add_goes_above_the_lines_for_all(ssh):
    assert ssh.save({"alias": "new", "host": "h.example", "port": "2222"}) == ""
    text = ssh.CONFIG.read_text()
    assert text.index("Host new") < text.index("# for all") < text.index("Host *")
    said = subprocess.run(["ssh", "-F", str(ssh.CONFIG), "-G", "new"], capture_output=True, text=True).stdout
    assert "hostname h.example\n" in said and "port 2222\n" in said and "serveraliveinterval 20\n" in said


def test_change_keeps_what_it_does_not_know(ssh):
    one = ssh.find("lap") | {"alias": "laptop", "title": "Laptop", "user": "me"}
    assert ssh.save(one, "lap") == ""
    text = ssh.CONFIG.read_text()
    assert "ForwardAgent yes" in text and "Match originalhost laptop exec" in text and "# the laptop\nHost laptop\n" in text
    assert ssh.find("laptop")["user"] == "me"
    assert ssh.save(ssh.find("old") | {"user": ""}, "old") == ""
    assert "Host old other" in ssh.CONFIG.read_text() and "User root" not in ssh.CONFIG.read_text()


def test_delete(ssh):
    assert ssh.delete("old") == ""
    assert ssh.CONFIG.read_text() == CONFIG.replace("Host old other\n  # Title: Old one\n  HostName 1.2.3.4\n  User root\n\n", "")
    assert ssh.delete("old")


@pytest.mark.parametrize("bad", [
    {"alias": "-oProxyCommand=x"}, {"alias": "a b"}, {"alias": "*"}, {"alias": "lap"}, {"host": "h\n  ProxyCommand touch /tmp/x"},
    {"host": "-x"}, {"user": "a b"}, {"port": "70000"}, {"through": "$(x)"}, {"title": "x\nHost evil"}, {"title": "x\u2028Host evil"}, {"title": "x\x85Host evil"},
    {"title": "x\x0cHost evil"}, {"title": "x\rHost evil"}, {"key": "/nowhere"}])
def test_refused(ssh, bad):
    assert ssh.save({"alias": "new", "host": "h.example"} | bad)
    assert ssh.CONFIG.read_text() == CONFIG


@pytest.mark.parametrize("text, kind, about", [
    ("me@h.example's password: ", "password", "me@h.example"),
    ("(me@h.example) Password: ", "password", "me@h.example"),
    ("(me@h.example) Verification code: ", "other", "me@h.example"),
    ("(me@evil) Enter passphrase for key '/home/me/.ssh/id': ", "other", "me@evil"),
    ("(me@evil) Your bank password: ", "other", "me@evil"),
    ("(me@evil) Are you sure you want to continue connecting (yes/no)? ", "other", "me@evil"),
    ("Enter passphrase for key '/home/me/.ssh/id': ", "passphrase", "/home/me/.ssh/id"),
    ("The authenticity of host 'h.example (1.2.3.4)' can't be established.\nAre you sure you want to continue connecting (yes/no/[fingerprint])? ",
     "trust", "h.example"),
])
def test_what_ssh_asks(text, kind, about):
    assert load("blackwall-ssh-ask").meaning(text) == (kind, about)


def test_a_warning_of_ssh_is_shown():
    ask = load("blackwall-ssh-ask")
    usual = ("The authenticity of host 'h (1.2.3.4)' can't be established.\nED25519 key fingerprint is: SHA256:abc\n"
             "This key is not known by any other names.\nAre you sure you want to continue connecting (yes/no/[fingerprint])? ")
    assert ask.doubts(usual) == ""
    assert "different type" in ask.doubts("The authenticity of host 'h (1.2.3.4)' can't be established\nbut keys of different type are already known for this host.\n" + usual)


def test_a_password_belongs_to_one_port(ssh):
    ssh.save({"alias": "a", "host": "h.example", "user": "u"})
    ssh.save({"alias": "b", "host": "h.example", "user": "u", "port": "2222"})
    assert ssh.account_of("a") == "u@h.example:22" and ssh.account_of("b") == "u@h.example:2222"


def test_only_a_newline_ends_a_line(ssh):
    """ssh reads the rest as part of a comment; writing it back must not make a line of it."""
    before = CONFIG.replace("# Title: Old one", "# Title: Old\u2028ProxyCommand evil\x85one\x0ctwo")
    ssh.CONFIG.write_text(before)
    assert ssh.save({"alias": "new", "host": "h.example"}) == ""
    assert ssh.delete("new") == ""
    assert ssh.CONFIG.read_text().split("\n").count("ProxyCommand evil") == 0
    assert "# Title: Old\u2028ProxyCommand evil\x85one\x0ctwo\n" in ssh.CONFIG.read_text()


@pytest.mark.parametrize("option, checked", [
    ("StrictHostKeyChecking=ask", True), ("StrictHostKeyChecking=yes", True), ("StrictHostKeyChecking=accept-new", False),
    ("StrictHostKeyChecking=no", False), ("StrictHostKeyChecking=off", False), ("NoHostAuthenticationForLocalhost=yes", False)])
def test_a_saved_password_needs_a_checked_key(ssh, option, checked):
    assert ssh.endpoint(["-F", "/dev/null", "-o", option, "127.0.0.1"])["checked"] is checked


def test_no_answer_of_ssh_is_not_a_checked_key(ssh):
    assert ssh.endpoint(["-F", "/nowhere/config", "h"])["checked"] is False
