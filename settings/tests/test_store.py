import importlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class Store(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        os.environ["BW_SETTINGS_DIR"] = self.dir.name
        import blackwall_settings.store as store
        self.s = importlib.reload(store)
        self.asked = []
        self.answer = (True, "ok")
        self.s.run = lambda *cmd, **_: (self.asked.append(cmd), self.answer)[1]

    def tearDown(self):
        self.dir.cleanup()

    def test_table_nests_and_types(self):
        self.assertEqual(self.s.table({"input:touchpad:tap_to_click": True, "input:sensitivity": -0.5}),
                         '{ ["input"] = { ["touchpad"] = { ["tap_to_click"] = true }, ["sensitivity"] = -0.5 } }')

    def test_text_cannot_leave_its_quotes(self):
        text = self.s.lua('us" }) os.execute("x")\\ \n')
        self.assertEqual(text.count('"'), 2)
        self.assertNotIn("\n", text)

    def test_a_strange_name_is_refused(self):
        with self.assertRaises(ValueError):
            self.s.table({'a"] = os.exit() --:b': 1})

    def test_refused_value_is_not_kept(self):
        self.answer = (True, "error: no such option")
        self.assertFalse(self.s.set_option("general:gaps_in", 7)[0])
        self.assertEqual(self.s.load(), {})

    def test_set_and_reset(self):
        self.assertTrue(self.s.set_option("general:gaps_in", 7)[0])
        self.assertIn('["gaps_in"] = 7', self.s.LUA.read_text())
        self.s.reset_option("general:gaps_in")
        self.assertNotIn("gaps_in", self.s.LUA.read_text())
        self.assertEqual(self.asked[-1], ("hyprctl", "reload"))

    def test_one_spelling_per_shortcut(self):
        self.assertEqual(self.s.plain("SUPER + Shift+W"), self.s.plain("shift+super + w"))

    def test_moving_a_shortcut(self):
        self.assertTrue(self.s.move_key("SUPER + W", "SUPER + CTRL + X")[0])
        self.assertIn('["super+w"] = "SUPER + CTRL + X"', self.s.KEYS_LUA.read_text())
        self.assertIn("already does: Close", self.s.move_key("SUPER + P", "CTRL + SUPER + x")[1])
        self.assertIn("workspace", self.s.move_key("SUPER + P", "SUPER + 3")[1])
        self.assertTrue(self.s.move_key("SUPER + P", "SUPER + W")[0])      # free now
        self.assertTrue(self.s.move_key("SUPER + P", False)[0])
        self.assertIn('["super+p"] = false', self.s.KEYS_LUA.read_text())

    def test_the_rice_has_no_clash_of_its_own(self):
        seen = [self.s.plain(k) for _g, k, _n in self.s.shortcuts()]
        self.assertEqual(len(seen), len(set(seen)))

    def test_rule_matches_one_class_exactly(self):
        text = self.s.rule_lua({"class": 'a.b") os.exit(', "what": "ws:3"})
        self.assertEqual(text.count('"'), 4)
        self.assertIn('workspace = "3"', text)
        self.assertIn("a\\092.b", text)

    def test_screen_is_kept_only_when_confirmed(self):
        now = {"name": "DP-1", "width": 1920, "height": 1080, "refreshRate": 60.0, "x": 0, "y": 0, "scale": 1.0}
        self.assertTrue(self.s.try_screen(now, scale=1.5)[0])
        self.assertNotIn("screens", self.s.load())
        self.s.keep_screen()
        self.assertEqual(self.s.load()["screens"]["DP-1"]["scale"], 1.5)
        self.assertIn('scale = "1.5"', self.s.LUA.read_text())

    def test_the_only_screen_stays_on(self):
        self.s.run = lambda *c, **k: (True, '[{"name": "DP-1"}]')
        now = {"name": "DP-1", "width": 1, "height": 1, "refreshRate": 60.0, "x": 0, "y": 0, "scale": 1}
        self.assertIn("only screen", self.s.try_screen(now, off=True)[1])

    def test_dictation(self):
        import tomllib
        s = self.s
        s.VOICE_CONF = s.STATE / "voxtype/config.toml"
        s.VOICE_CONF.parent.mkdir(parents=True)
        s.VOICE_CONF.write_text("mine")
        s.run = lambda *a, **k: (False, "")
        s.set_voice(sounds=False)
        self.assertEqual(s.load()["voice"].get("recent", []), [])       # a habit is no new setup
        self.assertEqual((s.VOICE_CONF.parent / "config.toml.mine").read_text(), "mine")
        s.set_voice(engine="whisper", language="en,ru", model="small")
        conf = tomllib.loads(s.VOICE_CONF.read_text())
        self.assertEqual((conf["whisper"]["language"], conf["hotkey"]["enabled"]), (["en", "ru"], False))
        s.set_voice(engine="server", language="ka", model='a"b')
        self.assertEqual(tomllib.loads(s.VOICE_CONF.read_text())["whisper"]["remote_model"], 'a"b')
        self.assertFalse(s.set_voice(endpoint="somewhere")[0])
        recent = s.load()["voice"]["recent"]
        self.assertEqual([r["engine"] for r in recent], ["whisper", "parakeet"])
        s.set_voice(**recent[0])                                        # back, and no doubles
        self.assertEqual([r["engine"] for r in s.load()["voice"]["recent"]], ["server", "parakeet"])
        self.assertEqual(s.voice()["model"], "small")

    def test_evening_colours(self):
        s = self.s
        s.UNITS = s.STATE / "units"
        ran = []
        s.run = lambda *a, **k: (ran.append(a), (False, ""))[1]
        self.assertFalse(s.set_night(**{"from": "25:00"})[0])
        self.assertFalse(s.set_night(to="21:00")[0])                    # no time in between
        s.set_night(**{"from": "9:30"})
        self.assertEqual(s.night()["from"], "09:30")
        self.assertFalse((s.UNITS / "blackwall-night.timer").exists())
        s.set_night(auto=True)
        self.assertIn("OnCalendar=09:30\nOnCalendar=07:00\n", (s.UNITS / "blackwall-night.timer").read_text())
        s.set_night(auto=False)
        self.assertIn("disable", ran[-1])

    def test_idle_times(self):
        self.s.subprocess = type("Quiet", (), {"Popen": staticmethod(lambda *a, **k: None), "DEVNULL": -3})
        self.assertEqual(self.s.idle_times(),
                         {"keys_off": 15, "dim": 120, "lock_battery": 300, "lock_charger": 900, "sleep": 900, "sleep_charger": 0})
        self.assertTrue(self.s.set_idle("lock_battery", 600)[0])
        text = self.s.IDLE.read_text()
        self.assertEqual([int(x) for x in self.s.re.findall(r"timeout = (\d+)", text)],
                         [15, 120, 600, 630, 900, 901, 930, self.s.NEVER])
        self.s.set_idle("sleep_charger", 3600)
        self.assertIn("timeout = 3600", self.s.IDLE.read_text())

    def test_typed_values_become_what_hyprland_takes(self):
        kinds = {"a:colour": "ffffffff 0deg", "a:pair": [0, 0], "a:gaps": "0 0 0 0", "a:word": "[[EMPTY]]"}
        self.s.descriptions = lambda: [{"name": k, "default": v} for k, v in kinds.items()]
        for name, typed, want in (
                ("a:colour", "80112233 0deg", "rgba(11223380)"), ("a:colour", "#ff8800", "rgba(ff8800ff)"),
                ("a:colour", "ff112233 80445566 45deg", {"colors": ["rgba(112233ff)", "rgba(44556680)"], "angle": 45}),
                ("a:pair", "3, -4.5", [3, -4.5]), ("a:gaps", "7", 7), ("a:word", "", None), ("a:word", "flat", "flat"),
                ("a:gaps", "1 2 3 4", {"top": 1, "right": 2, "bottom": 3, "left": 4})):
            self.assertEqual(self.s.meant(name, typed), want)
        self.assertFalse(self.s.set_option("a:colour", "blue")[0])
        self.assertEqual(self.s.table({"a:tap-to-click": [1, 2]}), '{ ["a"] = { ["tap_to_click"] = { 1, 2 } } }')

    def test_broken_file_is_not_fatal(self):
        self.s.FILE.write_text("{nope")
        self.assertEqual(self.s.load(), {})

    @unittest.skipUnless(subprocess.run(["which", "luac"], capture_output=True).returncode == 0, "no luac")
    def test_lua_parses(self):
        for name, value in {"input:kb_layout": 'us,"ge\\', "general:gaps_in": 5, "misc:vfr": True}.items():
            self.s.save("hypr", name, value)
        self.s.write_lua()
        subprocess.run(["luac", "-p", str(self.s.LUA)], check=True)


if __name__ == "__main__":
    unittest.main()


def test_every_link_to_a_settings_page_lands_somewhere():
    """Right clicks in the panels open PAGE:CARD; a renamed card would strand them."""
    import re
    from pathlib import Path
    from blackwall_settings import pages, system
    root = Path(__file__).resolve().parents[2]
    text = "\n".join(p.read_text() for p in (root / "eww").rglob("*.yuck"))
    links = re.findall(r"blackwall-(settings|menu) ([a-z]+)(?::([\w-]+))? &", text)
    assert len(links) > 12
    for which, page, card in links:
        book = {p.key: p for p in (pages if which == "settings" else system).build(True)}
        assert page in book, page
        if card:
            assert any(name.startswith(card) for name, _ in book[page].groups), f"{page}:{card}"
