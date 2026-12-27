"""The everyday `tailscale` command, without touching the real one."""
import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "blackwall-tailscale"
loader = importlib.machinery.SourceFileLoader("bw_tailscale", str(SCRIPT))
ts = importlib.util.module_from_spec(importlib.util.spec_from_loader("bw_tailscale", loader))
loader.exec_module(ts)

ROWS = [("aa11", "one.example", "me@example.com", True), ("bb22", "two.example", "me@example.com", False),
        ("cc33", "work.example", "boss@work.example", False)]


@pytest.mark.parametrize("args,words", [
    (["up"], [["ts-up"]]),
    (["set", "--accept-dns=false"], [["ts-dns", "off"]]),
    (["set", "--accept-routes", "--exit-node="], [["ts-routes", "on"], ["ts-exit", "none"]]),
    (["set", "--exit-node=100.1.2.3"], [["ts-exit", "100.1.2.3"]]),
])
def test_everyday_commands_use_the_helper(args, words):
    assert ts.translate(args) == words


@pytest.mark.parametrize("args", [
    ["status"], ["up", "--ssh"], ["set", "--ssh"], ["set", "--operator=x"], ["set", "--accept-dns", "--ssh"],
    ["set", "--exit-node=some-name"], ["ssh", "host"], []])
def test_everything_else_goes_to_the_real_program(args):
    assert ts.translate(args) is None


@pytest.mark.parametrize("word,ids", [("bb22", ["bb22"]), ("boss", ["cc33"]), ("two", ["bb22"]),
                                      ("me@example.com", ["aa11", "bb22"]), ("nobody", [])])
def test_finding_an_account(word, ids):
    assert [r[0] for r in ts.matching(ROWS, word)] == ids
