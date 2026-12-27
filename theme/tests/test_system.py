"""The System menu's commands: only the parts that decide something."""
import sys
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    loader = SourceFileLoader(name.replace("-", "_"), str(ROOT / "scripts" / name))
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


sys.path[:0] = [str(ROOT / "settings"), str(ROOT / "theme")]
from blackwall_settings import system as W  # noqa: E402

S = load("blackwall-system")


def test_updates_are_read_and_noise_is_not():
    assert S.updates(["mesa 1-1 -> 2-1", ":: Searching AUR", "", "yay 13.1.0-1 -> 13.1.1-1"]) == [
        ("mesa", "1-1", "2-1"), ("yay", "13.1.0-1", "13.1.1-1")]


def test_warnings():
    assert len(S.warnings(["linux", "hyprland"])) == 2
    assert S.warnings(["linux-firmware-whence", "hyprland-protocols"]) == []


def test_one_line_per_different_version():
    lines = ["3 100 5", "9 100 5", "12 200 7", "1 50 5"]
    assert S.versions(lines) == [("12", 200, 7), ("9", 100, 5), ("1", 50, 5)]


def test_projects_behind():
    table = ["REPO      BRANCH  UPSTREAM     AHEAD  BEHIND  DIRTY", "~/dev/a   main    origin/main  0      3       0",
             "~/dev/b   main    origin/main  4      0       0", "~/dev/c   main    -            -      -       0"]
    assert S.behind(table) == [("a", 3)]
    assert S.behind([]) == []


def test_every_button_of_the_window_can_run(monkeypatch):
    ran = []
    monkeypatch.setattr(W, "spawn", lambda *cmd: ran.append(cmd) or (True, ""))
    facts = {"machine": {}, "health": [{"what": "x", "more": "", "fix": ["a"], "fix_name": "mend"}], "updates": {"list": []},
             "saved": [("2026-08-24T18-57-17", "first")], "mine": [{"name": "htop", "mb": 1, "about": ""}],
             "found": [{"name": "htop", "from": "extra", "about": "", "here": False}]}
    monkeypatch.setitem(W.ASKED, "apps", "htop")
    names = {p.key for p in W.build(True)}
    for page in W.build(True):
        for _group, rows in page.groups + (page.more(facts) if page.more else []):
            for row in rows:
                if row.kind == "button" and row.title != "Look again":
                    row.set(None)
                for _n, _a, end in row.options(facts) if row.kind == "items" else ():
                    for _label, work in end if isinstance(end, list) else ():
                        assert getattr(work, "page", "home") in names
                        work()
    assert len(ran) > 20
    for part in (str(p) for cmd in ran for p in cmd):
        assert not part.startswith(str(ROOT)) or Path(part).exists(), part


def test_search_puts_the_named_package_first():
    text = ("aur/htop-vim 3-1 (+9 0.1) [1d]\n    vim keys\nextra/bashtop 1-1 (1 KiB 2 KiB)\n    like htop\n"
            "extra/htop 3.4-1 (1 KiB 2 KiB) (Installed)\n    Interactive process viewer")
    assert [(p["name"], p["here"]) for p in S.found_in(text, "htop")] == [("htop", True), ("htop-vim", False), ("bashtop", False)]
