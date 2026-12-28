"""Links, sign-in windows, programs at login, and the switches of the machine."""
import importlib.util
import json
import shutil
import subprocess
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "settings"))


def load(name):
    loader = SourceFileLoader(name.replace("-", "_"), str(ROOT / "scripts" / name))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def window(number, title="A - Google Chrome", **more):
    return {"class": "google-chrome", "stableId": number, "title": title, "pid": 1, "address": f"0x{number}", "pinned": False} | more


def test_a_link_goes_to_the_oldest_window():
    browser = load("blackwall-browser")
    found = browser.oldest([window("1800001f"), window("18000003"), window("180000a0")], lambda _pid: "")
    assert found["stableId"] == "18000003"


def test_private_popup_and_other_profiles_do_not_get_links():
    browser = load("blackwall-browser")
    windows = [window("1", "Secret - Google Chrome (Incognito)"), window("2", pinned=True), window("3", pid=7), window("4") | {"class": "chrome-app"}, window("9")]
    assert browser.oldest(windows, lambda pid: "/tmp/other" if pid == 7 else "")["stableId"] == "9"
    assert browser.oldest([], lambda _pid: "") is None


@pytest.mark.skipif(not shutil.which("lua"), reason="no lua here")
@pytest.mark.parametrize("args,popup", [
    ('"google-chrome", "Untitled - Google Chrome", "Sign in - Google Accounts - Google Chrome", false, 60', True),
    ('"google-chrome", "Untitled - Google Chrome", "Some page - Google Chrome", false, 60', True),
    ('"brave-browser", "Log in with X", "Log in with X", false, 60', True),
    ('"google-chrome", "Untitled - Google Chrome", "News - Google Chrome", false, 2', False),       # windows coming back after a start
    ('"google-chrome", "Untitled - Google Chrome", "Untitled - Google Chrome", false, 60', False),      # not known yet
    ('"google-chrome", "Untitled - Google Chrome", "Untitled - Google Chrome", false, 60, true', True),
    ('"google-chrome", "Untitled - Google Chrome", "New Tab - Google Chrome", false, 60, true', False),
    ('"google-chrome", "New Tab - Google Chrome", "New Tab - Google Chrome", false, 60', False),
    ('"google-chrome", "Untitled - Google Chrome", "Sign in - Google Accounts", true, 60', False),    # the only window
    ('"kitty", "Untitled", "sign in", false, 60', False),
])
def test_sign_in_windows_are_told_apart(args, popup):
    said = subprocess.run(["lua", "-e", f'local m = dofile("{ROOT}/hypr/lua/popups.lua"); print(m.is_popup({args}))'], capture_output=True, text=True)
    assert said.stdout.strip() == str(popup).lower(), said.stderr


@pytest.mark.skipif(not shutil.which("lua"), reason="no lua here")
@pytest.mark.parametrize("chain,klass,floats", [
    ("kitty,Hyprland", "google-chrome", True),                      # a command in a terminal
    ("fish,tmux: server,systemd", "google-chrome", True),           # the same inside tmux
    ("signal-desktop,systemd", "gthumb", True),                     # a program with a window (pid 101 below)
    ("sh,Hyprland,start-hyprland", "google-chrome", False),         # the launcher or a key
    ("kitty,Hyprland", "code", False),                              # an editor is a place to work
    ("kitty,Hyprland", "dev.zed.kitty", False),
])
def test_what_a_program_opens_floats(chain, klass, floats):
    names = ",".join(f'[{101 + i}]="{n}"' for i, n in enumerate(chain.split(",")))
    code = (f'local m = dofile("{ROOT}/hypr/lua/popups.lua"); local n = {{[100]="x",{names}}};'
            f'print(m.opened_by_program(100, "{klass}", {{[101]=n[101]=="signal-desktop" and "signal" or nil}},'
            ' function(p) if n[p] then return n[p], p + 1 end end))')
    said = subprocess.run(["lua", "-e", code], capture_output=True, text=True)
    assert said.stdout.strip() == str(floats).lower(), said.stderr


@pytest.mark.skipif(not shutil.which("lua"), reason="no lua here")
@pytest.mark.parametrize("args, floats", [
    ('"google-chrome", "GitHub - Google Chrome", false, 60', True), ('"google-chrome", "New Tab - Google Chrome", false, 60', False),
    ('"google-chrome", "GitHub - Google Chrome", true, 60', False), ('"google-chrome", "GitHub - Google Chrome", false, 3', False),
    ('"google-chrome", "New Incognito Tab - Google Chrome", false, 60', False), ('"signal", "Signal", false, 60', False),
])
def test_a_second_browser_window_on_a_page_was_opened_by_something(args, floats):
    said = subprocess.run(["lua", "-e", f'local m = dofile("{ROOT}/hypr/lua/popups.lua"); print(m.starts_on_a_page({args}))'], capture_output=True, text=True)
    assert said.stdout.strip() == str(floats).lower(), said.stderr


def test_programs_at_login_read_old_and_new_lists():
    login = load("blackwall-login-apps")
    apps = login.read('kitty.desktop\n{"id": "a.b.desktop", "names": ["Ab"], "ws": "3", "how": "float"}\nrubbish\n{"id": "x; rm"}\n')
    assert [a["id"] for a in apps] == ["kitty.desktop", "a.b.desktop"]
    assert login.belongs({"class": "ab"}, apps[1]) and not login.belongs({"class": "other"}, apps[1])
    told = login.places({"address": "0x1"}, apps[1])
    assert 'workspace = "3"' in told[0] and 'action = "enable"' in told[1]
    assert login.places({"address": "0x1"}, {"names": []}) == []


def test_administrator_rules_cannot_be_broken_out_of():
    from importlib.machinery import SourceFileLoader
    helper = SourceFileLoader("rights_helper", str(ROOT / "scripts/root/blackwall-rights-helper")).load_module()
    both = {'me"': {"org.freedesktop.login1.reboot": "YES"}, "you": {"org.b": "NO"}}
    text = helper.write(both)
    assert helper.read(text) == both and json.dumps('me"') in text
    assert helper.read(helper.write({"me": {'x"];evil()//': "NO", "org.c": "ROOT", "org.a.tool": "YES"}})) == {}
    assert helper.refused('x"];evil()//', "never") and helper.refused("org.a", "root") and not helper.refused("org.freedesktop.login1.reboot", "free")
    # Free is only what is known to be harmless.
    for action in ("org.freedesktop.policykit.exec", "org.freedesktop.systemd1.manage-units", "org.freedesktop.login1.set-wall-message", "org.freedesktop.login1.reboot.x", "org.unknown"):
        assert helper.refused(action, "free") and not helper.refused(action, "never")


def test_actions_of_a_polkit_file():
    from blackwall_settings import onepage
    found = onepage.actions('<policyconfig><action id="a.b"><description>Do it</description><description xml:lang="de">Tu</description>'
                            '<defaults><allow_active>auth_admin_keep</allow_active></defaults></action></policyconfig>')
    assert found == [{"id": "a.b", "words": "Do it", "usual": "auth_admin_keep"}]


@pytest.fixture
def power(monkeypatch, tmp_path):
    module = load("blackwall-power")
    done = []
    monkeypatch.setattr(module, "run", lambda *cmd, **_k: done.append(" ".join(cmd)) or "")
    monkeypatch.setattr(module, "hyprctl", lambda *cmd: done.append("dark") or "")
    monkeypatch.setattr(module, "battery", lambda: Path("/bat"))
    monkeypatch.setattr(module, "settings", lambda: {"awake": False})
    monkeypatch.setattr(module, "supply_online", lambda: "")
    module.done, module.told = done, {}
    monkeypatch.setattr(module, "tuned", lambda part, key, usual: module.told.get(key, usual))
    return module


def test_logind_keeps_the_switches_nobody_changed(power):
    assert power.ours() == ""
    power.happened("lid")
    assert power.done == ["loginctl lock-session"]
    power.done.clear()
    power.happened("button")
    assert power.done == []


def test_a_changed_lid_is_answered_here(power):
    power.told = {"lid_charger": "nothing"}
    assert power.ours() == "handle-lid-switch"
    power.happened("lid")                   # on battery, as it was: sleep, but now by us
    assert "systemctl suspend" in power.done
    power.done.clear()
    power.supply_online = lambda: "charger"
    power.happened("lid")
    assert power.done == ["dark"]


def test_keep_awake_only_locks(power):
    power.told = {"lid_battery": "off"}
    power.settings = lambda: {"awake": True}
    power.happened("lid")
    assert power.done == ["loginctl lock-session"]


def test_power_button(power):
    power.told = {"button": "sleep"}
    assert power.ours() == "handle-power-key"
    power.happened("button")
    assert power.done == ["loginctl lock-session", "systemctl suspend"]


def test_projects_say_whether_pulling_is_safe(monkeypatch):
    system = load("blackwall-system")
    monkeypatch.setattr(system, "out", lambda *_a, **_k: "REPO      BRANCH  UPSTREAM     AHEAD  BEHIND  DIRTY  CHECKED\n"
                        "~/dev/a   main    origin/main  0      4       0      now\n~/dev/b   main    origin/main  2      4       0      now\n"
                        "~/dev/c   main    origin/main  0      1       3      now\n~/dev/d   main    origin/main  0      0       0      now\n")
    found = {p["name"]: p for p in system.projects()}
    assert set(found) == {"a", "b", "c"}
    assert found["a"]["safe"] and not found["b"]["safe"] and "3 files" in found["c"]["why"]


@pytest.mark.skipif(not shutil.which("lua"), reason="no lua here")
@pytest.mark.parametrize("pid, name, dialog", [
    (7, "whatsapp-linux-desktop", "true"),      # the file dialog of WhatsApp, pid 7
    (7, "WhatsApp Desktop", "false"),           # its second window
    (8, "whatsapp-linux-desktop", "false"),     # another process
])
def test_a_dialog_is_known_by_its_process(pid, name, dialog):
    code = (f'local m = dofile("{ROOT}/hypr/lua/popups.lua"); print(m.is_dialog("b", {pid}, "{name}", '
            f'{{{{address="a", pid=7, class="WhatsApp Desktop"}}, {{address="b", pid={pid}, class="{name}"}}}}))')
    assert subprocess.run(["lua", "-e", code], capture_output=True, text=True).stdout.strip() == dialog
