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
