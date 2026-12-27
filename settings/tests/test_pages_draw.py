"""Buttons get the colour of what they do, and the glass sliders stand where the glass is."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "settings"))
KIT = (ROOT / "settings/blackwall_settings/kit.py").read_text()
rules = {}
exec(KIT[KIT.index("TAKES = "):KIT.index("def glide")], rules)      # without GTK, which the tests do not have


@pytest.mark.parametrize("title, colour", [("Remove", ["neg"]), ("Cancel", ["neg"]), ("Forget these failures", ["neg"]), ("Go back", ["neg"]),
                                           ("Add", ["pos"]), ("Keep it", ["pos"]), ("Choose", []), ("", [])])
def test_tone(title, colour):
    assert rules["tone"](title) == colour


def test_negative_buttons_turn_white_beside_a_red_accent():
    sys.path.insert(0, str(ROOT / "theme"))
    from blackwall_theme.color import Colour
    from blackwall_theme.tokens import BAD
    far = lambda accent: abs((Colour.parse(accent).oklch[2] - BAD.oklch[2] + 180) % 360 - 180)
    assert far("#C56B3D") < 30 and far("#D0453B") < 30 and far("#78AEC5") > 30 and far("#E4B363") > 30


def test_glass_kind_and_one_slider(monkeypatch, tmp_path):
    from blackwall_settings import store
    monkeypatch.setattr(store, "FILE", tmp_path / "settings.json")
    monkeypatch.setattr(store, "LOOK_LUA", tmp_path / "look.lua")
    monkeypatch.setattr(store, "run", lambda *a, **k: (True, ""))
    store.set_look("glass", "move", "touch")
    store.set_look("glass", "blur", 30)
    store.set_glass_kind("lens")
    kept = store.load()["glass"]
    assert kept == {"move": "touch", "kind": "lens"}                # a kind starts the sliders over
    assert store.glass_now(kept, True, "blur") == store.GLASS["lens"]["blur"]
    store.set_look("glass", "bend", 20)
    written = (tmp_path / "look.lua").read_text()
    assert '["bend"] = 20' in written and '["edge"] = 80' in written
    store.set_glass_kind("")
    assert not re.search("bend|edge", (tmp_path / "look.lua").read_text())


def test_all_glass_values_are_sliders():
    from blackwall_settings import store
    for one in [*store.GLASS.values(), *store.GLASS_OWN.values()]:
        assert set(one) == {"blur", "bend", "colour", "edge", "light", "dim"} and all(0 <= v <= 100 for v in one.values())
