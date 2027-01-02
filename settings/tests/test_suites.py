"""The programs of a suite share one tile in the app menu."""
import pytest

pytest.importorskip("gi")
from blackwall_settings import launcher, shelf  # noqa: E402


@pytest.fixture
def kept(monkeypatch, tmp_path):
    monkeypatch.setattr(shelf, "FILE", tmp_path / "menus.json")
    monkeypatch.setattr(shelf, "STATE", tmp_path)
    return shelf.Shelf("apps")


def item(key, weight=0):
    return launcher.Item(key, key=key + ".desktop", weight=weight)


def test_a_suite_is_one_tile_as_important_as_its_most_used_program(kept):
    out = launcher.folded([item("kitty"), item("libreoffice-calc", 7), item("libreoffice-writer", 2)], kept)
    assert [i.name for i in out] == ["kitty", "LibreOffice"]
    assert out[1].weight == 7 and len(out[1].inside) == 2


def test_hidden_programs_stay_out_and_one_alone_needs_no_tile(kept):
    kept.hide("libreoffice-writer.desktop", True)
    out = launcher.folded([item("libreoffice-calc"), item("libreoffice-writer")], kept)
    assert [i.name for i in out] == ["libreoffice-calc", "libreoffice-writer"]


def test_a_folder_of_ones_own_takes_apps_from_the_menu(kept):
    apps = [item("kitty", 9), item("code", 3), item("gimp")]
    work = kept.new_folder("Work", ["kitty.desktop", "code.desktop", "not-installed.desktop"])
    out = launcher.folded(apps, kept)
    assert [i.name for i in out] == ["gimp", "Work"]
    assert out[1].folder and out[1].weight == 9 and out[1].sub == "2 programs"
    kept.put("gimp.desktop", work)
    kept.put("kitty.desktop")
    again = shelf.Shelf("apps")                 # also after a restart
    assert [i.name for i in launcher.folded(apps, again)] == ["kitty", "Work"]
    again.dissolve(work)
    assert [i.name for i in launcher.folded(apps, again)] == ["kitty", "code", "gimp"]


def test_an_app_is_in_one_folder_only_and_an_empty_folder_stays(kept):
    one = kept.new_folder("One", ["kitty.desktop"])
    kept.new_folder("Two", ["kitty.desktop"])
    assert kept.folder(one)["apps"] == [] and kept.folder_of("kitty.desktop")["name"] == "Two"
    out = launcher.folded([item("kitty")], kept)
    assert [(i.name, i.sub, i.folder) for i in out] == [("One", "Empty", True), ("Two", "1 program", True)]


def test_a_suite_taken_apart_stays_apart(kept):
    office = [item("libreoffice-calc"), item("libreoffice-writer")]
    kept.dissolve("suite:libreoffice-")
    assert len(launcher.folded(office, shelf.Shelf("apps"))) == 2
    kept.apart.clear()
    kept.new_folder("Office", ["libreoffice-calc.desktop"], "libreoffice-")     # a changed one is not folded twice
    assert [i.name for i in launcher.folded(office, kept)] == ["libreoffice-writer", "Office"]


def test_folders_head_now_and_then(kept):
    kept.new_folder("Work", ["code.desktop"])
    items = launcher.folded([item("kitty", 20), item("mpv", 5), item("gimp", 2), item("code", 90)], kept)
    assert [i.name for i in kept.sections(items)[0][1]] == ["kitty", "mpv", "Work", "gimp"]
    kept.group = True
    assert {title: [i.name for i in inside] for title, inside in kept.sections(items)}["Now and then"] == ["Work", "gimp"]
