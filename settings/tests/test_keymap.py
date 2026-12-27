import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from blackwall_settings import keymap, store


@pytest.fixture
def kept(monkeypatch):
    data = {}
    monkeypatch.setattr(store, "load", lambda: data)
    return data


def flat(tab):
    return {store.plain(e["key"]): e for _g, rows in keymap.combos(tab) for e in rows if e["key"]}


def test_every_combination_is_there_once_and_set_ones_come_first(kept):
    for tab in keymap.MODS:
        groups = keymap.combos(tab)
        keys = [store.plain(e["key"]) for _g, rows in groups for e in rows]
        assert len(keys) == len(set(keys)) >= len(keymap.KEYS)
        assert all(e["name"] for e in groups[0][1]) and not any(e["name"] for e in groups[1][1])


def test_moved_off_and_own_ones(kept):
    kept.update(keys={"super+w": "SUPER + X", "super+e": False}, own={"list": [{"key": "SUPER + J2", "run": "x", "name": "Mine"}, {"key": "SUPER + Home", "run": "y", "name": "Yours"}]})
    now = flat("SUPER")
    assert now["super+x"]["name"] == "Close" and now["super+x"]["moved"] and now["super+w"]["kind"] == "free"
    assert now["super+e"]["kind"] == "free" and now["super+home"]["name"] == "Yours" and "super+j2" in now
    assert [e["name"] for _g, rows in keymap.combos("own") for e in rows] == ["Mine", "Yours"]
    assert any(e["name"] == "Emoji" and not e["key"] for _g, rows in keymap.combos("set") for e in rows)


def test_no_bind_of_the_rice_is_missing_from_the_list(kept):
    """A key set in the files but not named here would look empty, and could be given away twice."""
    import re
    lua = Path(__file__).resolve().parents[2] / "hypr/lua"
    named = set(keymap.taken())
    text = re.sub(r"--.*", "", (lua / "keybinds.lua").read_text() + (lua / "laptop.lua").read_text())
    text = re.sub(r'hl\.define_submap\(.*?\nend\)', "", text, flags=re.S)
    found = [("SUPER" + k) if s else k for s, k in re.findall(r'hl\.bind\((SUPER \.\. )?"([^"]+)"\s*,', text)]
    assert len(found) > 60
    assert [k for k in found if store.plain(k) not in named and not k.startswith(("switch:", "mouse:"))] == []


def test_keys_read_like_on_the_keyboard():
    assert keymap.told("SUPER + bracketleft") == "Super + [" and keymap.told("XF86Launch1") == "ROG key" and keymap.told("shift + super + a") == "Super + Shift + A"
