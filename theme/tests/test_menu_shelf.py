"""The app menu and wallpaper picker: order, groups and hidden ones."""
import importlib
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "settings"))


@pytest.fixture
def shelf(tmp_path, monkeypatch):
    monkeypatch.setenv("BW_SETTINGS_DIR", str(tmp_path))
    return importlib.reload(importlib.import_module("blackwall_settings.shelf"))


def item(name, weight=0, added=0, kind=""):
    return SimpleNamespace(name=name, key=f"{name.lower()}.desktop", weight=weight, added=added, kind=kind)


def names(sections):
    return [(title, [i.name for i in items]) for title, items in sections]


def test_most_used_first_and_the_same_choice_turns_it(shelf):
    one = shelf.Shelf("apps")
    things = [item("Calc", 1), item("Brave", 9), item("Atlas")]
    assert names(one.sections(things)) == [("", ["Brave", "Calc", "Atlas"])]
    one.choose("name")
    assert names(one.sections(things)) == [("", ["Atlas", "Brave", "Calc"])]
    one.choose("name")
    assert names(shelf.Shelf("apps").sections(things)) == [("", ["Calc", "Brave", "Atlas"])], "the order is kept for the next time"


def test_helpers_are_hidden_until_asked_for_and_stay_apart(shelf):
    one = shelf.Shelf("apps")
    things = [item("bvnc"), item("Brave")]
    assert names(one.sections(things)) == [("", ["Brave"])]
    one.all_hidden = one.group = True
    assert names(one.sections(things)) == [("Not opened yet", ["Brave"]), ("Hidden", ["bvnc"])]
    one.hide("bvnc.desktop", False)
    one.hide("brave.desktop", True)
    again = shelf.Shelf("apps")
    assert again.all_hidden
    assert names(again.sections(things)) == [("Not opened yet", ["bvnc"]), ("Hidden", ["Brave"])]
    again.all_hidden = False
    assert names(again.sections(things)) == [("Not opened yet", ["bvnc"])]


def test_groups_follow_the_order(shelf):
    one = shelf.Shelf("apps")
    one.group = True
    now = time.time()
    things = [item("Atlas", added=now - 60, kind="Work"), item("Brave", added=now - 5 * 86400, kind="Internet"), item("7zip", added=1, kind="Tools")]
    one.choose("added")
    assert names(one.sections(things)) == [("Today", ["Atlas"]), ("This week", ["Brave"]), ("Earlier", ["7zip"])]
    one.choose("kind")
    assert [title for title, _ in one.sections(things)] == ["Internet", "Work", "Tools"]
    one.choose("name")
    assert [title for title, _ in one.sections(things)] == ["0 to 9", "A", "B"]


def test_the_two_lists_do_not_mix(shelf):
    shelf.Shelf("wall").choose("colour")
    shelf.Shelf("apps").choose("name")
    assert (shelf.Shelf("wall").sort, shelf.Shelf("apps").sort) == ("colour", "name")


def test_colour_of_a_picture(shelf):
    assert shelf.hue_of(bytes([200, 20, 20]) * 50, 3) == "Red"
    assert shelf.hue_of(bytes([20, 40, 200]) * 50, 3) == "Blue"
    assert shelf.hue_of(bytes([90, 90, 90]) * 50, 3) == "Grey"
