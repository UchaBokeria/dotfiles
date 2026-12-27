"""The System menu's commands: only the parts that decide something."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    loader = SourceFileLoader(name.replace("-", "_"), str(ROOT / "scripts" / name))
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


S, M = load("blackwall-system"), load("blackwall-menu")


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


def test_every_menu_entry_can_run():
    for rows in M.MENU.values():
        for _icon, name, _about, cmd in rows:
            for part in cmd:
                part = str(part)
                if part.startswith(str(ROOT)):
                    assert Path(part).exists(), f"{name}: {part}"
