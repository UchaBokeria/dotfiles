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
             "saved": [("2026-08-24T18-57-17", "first")], "numbers": {"metrics": [], "leftovers": [{"what": "Logs", "bytes": 2e9}]}, "kept": {},
             "memories": [{"id": "a1", "text": "Likes tea", "at": 1700000000, "times": 2}, {"id": "b2", "text": "Has a cat", "at": 1700000000}],
             "projects": [{"name": "a", "path": "/a", "branch": "main", "new": 2, "safe": True, "why": ""}]}
    names = {p.key for p in W.build(True)}
    for page in W.build(True):
        for _group, rows in page.groups + (page.more(facts) if page.more else []):
            for row in rows:
                if row.kind == "button" and hasattr(row.set, "page"):
                    assert row.set.page in names
                elif row.kind == "button":
                    row.set(None)
                for _n, _a, end in row.options(facts) if row.kind == "items" else ():
                    for _label, work in end if isinstance(end, list) else ():
                        assert W.ALIAS.get(getattr(work, "page", "home"), (getattr(work, "page", "home"),))[0] in names
                        work()
    assert len(ran) > 20
    for part in (str(p) for cmd in ran for p in cmd):
        assert not part.startswith(str(ROOT)) or Path(part).exists(), part


def test_search_puts_the_named_package_first():
    text = ("aur/htop-vim 3-1 (+9 0.1) [1d]\n    vim keys\nextra/bashtop 1-1 (1 KiB 2 KiB)\n    like htop\n"
            "extra/htop 3.4-1 (1 KiB 2 KiB) (Installed)\n    Interactive process viewer")
    assert [(p["name"], p["here"]) for p in S.found_in(text, "htop")] == [("htop", True), ("htop-vim", False), ("bashtop", False)]


def test_installed_reads_what_pacman_wrote(tmp_path):
    for name, more in (("htop", "%SIZE%\n2097152\n\n%INSTALLDATE%\n1700000000\n\n"), ("libnl", "%REASON%\n1\n\n"), ("vim", "%SIZE%\n9999999\n\n")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "desc").write_text(f"%NAME%\n{name}\n\n%DESC%\nAbout {name}\n\n{more}%VALIDATION%\npgp\n\n")
    found = S.installed(tmp_path)
    assert [p["name"] for p in found] == ["vim", "htop"]
    assert found[1] == {"name": "htop", "about": "About htop", "mb": 2.0, "date": 1700000000}


def test_suggestions():
    from blackwall_settings import packages as P
    everything = P.available("extra/audacity 1:3.7-1 [installed]\n    Edit sound\nextra/sox 14-1\n    Record and edit sound\n",
                             "audacity\tAUR\naudacity-git\tAUR\nnot-audacity\tAUR\nsox\textra\n")
    assert everything["audacity"] == ("extra", "Edit sound") and everything["audacity-git"][0] == "aur"
    assert P.suggest(everything, "audacity") == ["audacity", "audacity-git", "not-audacity"]
    assert P.suggest(everything, "record sound") == ["sox"]
    assert P.suggest(everything, "nothing like it") == [] and P.suggest(everything, " ") == []
    assert P.complete(["audacity", "audacity-git", "audacious"], "aud") == "audaci"
    assert P.complete(["audacity"], "audacity") == "audacity" and P.complete([], "x") == "x"


def test_spotify_is_dressed_again_only_after_an_update(tmp_path, monkeypatch):
    monkeypatch.setattr(S.shutil, "which", lambda _: "/usr/bin/x")
    monkeypatch.setattr(S, "out", lambda *_: "blackwall")
    assert not S.spotify_plain(tmp_path)
    (tmp_path / "xpui.spa").touch()
    assert S.spotify_plain(tmp_path)
    monkeypatch.setattr(S, "out", lambda *_: "")
    assert not S.spotify_plain(tmp_path)


def test_unused_memories_go_only_one_click_at_a_time(monkeypatch):
    ran = []
    monkeypatch.setattr(W, "spawn", lambda *cmd: ran.append(cmd) or (True, ""))
    rows = list(W.forgotten({"memories": [{"id": "a1", "text": "Likes tea", "at": 1700000000, "times": 2}, {"id": "b2", "text": "Has a cat", "at": 1700000000}]}))
    assert [r[0] for r in rows] == ["2 memories", "Likes tea", "Has a cat"] and not ran
    rows[1][2][0][1]()
    assert ran[0][1:] == ("--forget", "a1")
    assert not list(W.forgotten({}))
