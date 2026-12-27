"""blackwall-session against a made-up Hyprland: nothing is started or moved."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import re
import shlex
import socket
import stat
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "blackwall-session"


class Desktop:
    """Answers the queries and obeys enough of the dispatchers to be checked."""

    def __init__(self):
        self.windows, self.dispatched, self.evals = [], [], []
        self.opens = {}                  # program -> windows it opens when started
        self.active = 1
        self.monitors = [{"id": 0, "name": "DP-1", "x": 0, "y": 0, "width": 1920, "height": 1080,
                          "scale": 1, "transform": 0, "focused": True}]
        self.serial, self.focused = 0, {}

    def window(self, cls, ws=1, title="", pid=None, **extra):
        self.serial += 1
        name = str(ws) if isinstance(ws, int) else ws
        client = {"address": f"0x{self.serial:x}", "stableId": f"s{self.serial}", "mapped": True,
                  "class": cls, "initialClass": cls, "title": title, "pid": pid or 1000 + self.serial,
                  "workspace": {"id": ws if isinstance(ws, int) else -99, "name": name,
                                "type": "special" if name.startswith("special") else "normal"},
                  "monitor": 0, "floating": True, "at": [100, 100], "size": [800, 600],
                  "fullscreen": 0, "fullscreenClient": 0, "tags": []} | extra
        self.windows.append(client)
        return client

    def hyprctl(self, *args):
        if args[0] == "dispatch":
            self.dispatch(args[1])
            return "ok"
        if args[0] == "eval":
            self.evals.append(args[1])
            return "ok"
        active = {"id": self.active, "name": str(self.active)}
        return json.dumps({
            "clients": self.windows,
            "monitors": [m | {"activeWorkspace": active} for m in self.monitors],
            "activeworkspace": active,
            "activewindow": self.focused,
            "workspaces": [w["workspace"] | {"monitor": "DP-1"} for w in self.windows],
        }[args[0]])

    def dispatch(self, expression):
        self.dispatched.append(expression)
        if found := re.match(r'hl\.dsp\.exec_cmd\("((?:\\.|[^"])*)", \{ workspace = "(\S+) silent"', expression):
            argv = shlex.split(re.sub(r"\\(.)", r"\1", found[1]))
            program = "kitty" if "kitty" in argv else Path(argv[0]).name
            waiting = self.opens.get(program, [])
            if program == "kitty":                  # one window per start
                waiting = [waiting.pop(0)] if waiting else []
            else:
                self.opens[program] = []
            for n, (cls, title) in enumerate(waiting):
                self.window(cls, int(found[2]) if n == 0 else self.active, title)
        elif found := re.search(r"focus\(\{ workspace = \"(\d+)\"", expression):
            self.active = int(found[1])

    def started(self):
        return [d for d in self.dispatched if "exec_cmd" in d]


class Silent:
    def wait(self, timeout):
        pass


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.dont_write_bytecode", True)
    loader = importlib.machinery.SourceFileLoader("blackwall_session", str(SCRIPT))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("blackwall_session", loader))
    loader.exec_module(module)
    state = tmp_path / "state"
    for name, value in {"STATE": state, "SETTINGS": state / "session.json",
                        "SNAPSHOT": state / "snapshot.json", "PREVIOUS": state / "prev.json",
                        "BOOTMARK": state / "boot", "RUN": tmp_path / "run", "BOOT_ID": tmp_path / "boot_id",
                        "DATA": tmp_path / "data", "HOME": tmp_path, "WAIT": 0.02}.items():
        monkeypatch.setattr(module, name, value)
    module.BOOT_ID.write_text("boot-1\n")
    desk = module.desk = Desktop()
    module.commands, module.tmux, module.kitty, module.now = [], "", {}, [1000.0]
    module.shutting_down = False

    def run(*cmd, timeout=5):
        module.commands.append(cmd)
        if cmd[:2] == ("tmux", "list-clients"):
            return module.tmux
        if cmd[0] == "kitten":
            return module.kitty.get(cmd[3])
        return ""

    apps = tmp_path / "data" / "applications"
    apps.mkdir(parents=True)

    def entry(name, exe, extra=""):
        (apps / f"{name}.desktop").write_text(f"[Desktop Entry]\nName={name}\nExec={exe}\n{extra}\n"
                                              "[Desktop Action x]\nExec=wrong\n")

    entry("google-chrome", "/usr/bin/google-chrome-stable %U", "StartupWMClass=Google-chrome")
    entry("signal", "signal-desktop -- %u", "StartupWMClass=signal")
    entry("org.kde.dolphin", "dolphin %u")
    entry("kitty", "kitty")
    entry("viewer-app", "/opt/x/imv-bin %F")
    module.entry = entry
    monkeypatch.setattr(module, "app_dirs", lambda: [apps])
    monkeypatch.setattr(module, "run", run)
    monkeypatch.setattr(module, "hyprctl", desk.hyprctl)
    monkeypatch.setattr(module, "instance", lambda: "hypr-1")
    monkeypatch.setattr(module, "stopping", lambda: module.shutting_down)
    monkeypatch.setattr(module, "clock", lambda: module.now[0])
    monkeypatch.setattr(module, "Opened", Silent)
    return module


def saved(session, path=None):
    return json.loads((path or session.SNAPSHOT).read_text())


def classes(session, path=None):
    return sorted(w["class"] for w in saved(session, path)["windows"])


def reboot(session):
    session.BOOT_ID.write_text("boot-2\n")
    session.desk.windows = []


def switched_on(session):
    session.write(session.SETTINGS, '{"on": true}')


# ---- the snapshot ---------------------------------------------------------

def test_windows_closing_one_by_one_at_shutdown_stay_saved(session):
    desk = session.desk
    for cls in ("a", "b", "c", "d"):
        desk.window(cls)
    session.save(auto=True)
    for _ in range(3):
        desk.windows.pop()
        session.now[0] += 40          # slow to close, never quiet for a minute
        session.save(auto=True)
    assert classes(session) == ["a", "b", "c", "d"]
    desk.windows.clear()
    session.now[0] += 300
    assert session.save(auto=True) is False
    assert classes(session) == ["a", "b", "c", "d"]


def test_a_window_closed_on_purpose_leaves_after_a_quiet_minute(session):
    session.desk.window("a")
    session.desk.window("b")
    session.save(auto=True)
    session.desk.windows.pop()
    session.now[0] += 5
    session.save(auto=True)
    assert classes(session) == ["a", "b"]
    session.now[0] += session.HOLD
    session.save(auto=True)
    assert classes(session) == ["a"]
    assert classes(session, session.PREVIOUS) == ["a", "b"]


def test_nothing_is_written_while_the_machine_is_stopping(session):
    session.desk.window("a")
    session.desk.window("b")
    session.save(auto=True)
    session.shutting_down = True
    session.desk.windows.pop()
    session.now[0] += 600
    assert session.save(auto=True) is False
    assert classes(session) == ["a", "b"]


def test_another_boot_is_replaced_but_kept_as_previous(session):
    session.desk.window("a")
    session.save(auto=True)
    reboot(session)
    session.desk.window("b")
    session.save(auto=True)
    assert classes(session) == ["b"]
    assert classes(session, session.PREVIOUS) == ["a"]


def test_the_file_is_private_and_holds_no_command_line(session):
    session.tmux = "501\twork\t/srv/project\n"
    window = session.desk.window("kitty", title="mysql -pSECRET", pid=77)
    session.kitty["unix:@mykitty-77"] = json.dumps([{"tabs": [{"is_active": True, "windows": [{
        "is_active": True, "title": window["title"], "cwd": "/home/x",
        "foreground_processes": [{"pid": 501, "cmdline": ["mysql", "-pSECRET"], "cwd": "/home/x"}]}]}]}])
    session.save()
    assert stat.S_IMODE(session.SNAPSHOT.stat().st_mode) == 0o600
    assert "SECRET" not in session.SNAPSHOT.read_text()
    record = saved(session)["windows"][0]
    assert (record["tmux"], record["cwd"]) == ("work", "/srv/project")


def test_folder_and_tmux_session_survive_a_query_that_fails(session):
    session.tmux = "501\twork\t/srv/project\n"
    session.desk.window("kitty", pid=77)
    session.kitty["unix:@mykitty-77"] = json.dumps([{"tabs": [{"windows": [{
        "cwd": "/home/x", "foreground_processes": [{"pid": 501}]}]}]}])
    session.save(auto=True)
    session.tmux, session.kitty = None, {}          # both going away at logout
    session.save(auto=True)
    record = saved(session)["windows"][0]
    assert (record["tmux"], record["cwd"]) == ("work", "/srv/project")


def test_own_surfaces_and_special_workspaces_are_not_saved(session):
    desk = session.desk
    for cls in ("eww", "Rofi", "dev.archpilot.ui", "xdg-desktop-portal-gtk",
                "org.kde.polkit-kde-authentication-agent-1", "hyprpolkitagent"):
        desk.window(cls)
    desk.window("signal", "special:f9")
    desk.window("zenity", tags=["portal-dialogs*"])
    desk.window("org.kde.dolphin")
    session.save()
    assert classes(session) == ["org.kde.dolphin"]


def test_auto_save_waits_for_restore_and_the_setting(session):
    session.desk.window("a")
    session.auto_save()
    assert not session.SNAPSHOT.exists()            # off
    switched_on(session)
    session.auto_save()
    assert not session.SNAPSHOT.exists()            # restore has not had its turn
    session.claim()
    with session.locked("restore"):
        session.auto_save()
    assert not session.SNAPSHOT.exists()            # restore is running
    session.auto_save()
    assert classes(session) == ["a"]


def test_switching_on_keeps_restore_away_from_this_session(session, capsys):
    session.desk.window("a")
    session.main(["toggle"])
    assert session.is_on() and session.claimed() and classes(session) == ["a"]
    session.main(["toggle"])
    assert not session.is_on()
    capsys.readouterr()
    session.main(["status"])
    assert json.loads(capsys.readouterr().out) == {"on": False, "saved_at": 1000, "windows": 1,
                                                   "apps": ["a"]}


def test_status_before_anything_was_saved(session):
    assert session.status() == {"on": False, "saved_at": 0, "windows": 0, "apps": []}


def watch_with(session, monkeypatch, *messages):
    ours, hyprland = socket.socketpair()
    for message in messages:
        hyprland.sendall(message)
    hyprland.close()
    saves = []
    monkeypatch.setattr(session, "event_socket", lambda: ours)
    monkeypatch.setattr(session, "auto_save", lambda: saves.append(1))
    monkeypatch.setattr(session, "DEBOUNCE", 30)
    assert session.watch() == 0
    ours.close()
    return saves


def test_watch_leaves_without_saving_when_hyprland_goes(session, monkeypatch):
    assert watch_with(session, monkeypatch, b"closewindow>>1\n") == []


def test_only_one_watcher(session):
    with session.locked("watch"):
        assert session.watch() == 0


# ---- desktop entries ------------------------------------------------------

@pytest.mark.parametrize("cls,found", [
    ("google-chrome", "google-chrome"), ("Org.KDE.Dolphin", "org.kde.dolphin"),
    ("imv-bin", "viewer-app"), ("nothing", None),
])
def test_class_to_desktop_entry(session, cls, found):
    entry = session.entry_for({"class": cls}, session.desktop_entries())
    assert (entry and entry["id"]) == found


def test_entries_that_cannot_be_started_are_ignored(session):
    session.entry("htop", "htop", "Terminal=true")
    session.entry("gone", "gone", "Hidden=true")
    assert not {"htop", "gone"} & {e["id"] for e in session.desktop_entries()}


def test_exec_line_loses_its_placeholders(session):
    assert session.exec_argv('"/opt/a b/x" --uri=%u --p=100%% %U') == ["/opt/a b/x", "--p=100%"]


# ---- the plan -------------------------------------------------------------

def record(cls, ws="1", **extra):
    return {"key": f"{cls}{ws}{extra}", "class": cls, "initial_class": cls, "workspace": ws,
            "monitor": "DP-1", "floating": True, "at": [10, 70], "size": [800, 600],
            "fullscreen": 0, "fullscreen_client": 0} | extra


def test_the_plan(session, tmp_path):
    snapshot = {"windows": [
        record("kitty", "2", cwd=str(tmp_path), tmux="work"), record("kitty", "3", cwd="/gone", tmux=""),
        record("signal", "1"), record("signal", "4"),
        record("google-chrome", "1"), record("google-chrome", "5"), record("mystery"),
    ]}
    groups, skipped = session.make_plan(snapshot, session.desktop_entries())
    assert skipped == [{"class": "mystery", "reason": "no desktop entry"}]
    chrome, signal, first, second = groups
    assert chrome["command"] == ["/usr/bin/google-chrome-stable", "--restore-last-session"]
    assert len(chrome["windows"]) == len(signal["windows"]) == 2
    assert signal["command"] == ["signal-desktop", "--"]
    assert first["command"][:3] == ["kitty", "--directory", str(tmp_path)]
    assert first["command"][-1] == "work" and "new-session -A" in first["command"][-3]
    assert second["command"] == ["env", "START_TMUX=1", "kitty", "--directory", str(tmp_path)]


def test_position_is_kept_or_pushed_back_on_screen(session):
    monitors = session.desk.monitors
    snapshot = {"monitors": {"DP-1": {"w": 1920, "h": 1080}, "DP-2": {"w": 2560, "h": 1440}}}
    assert session.position(record("a", at=[1800, 70]), snapshot, monitors) == (1800, 70, 800, 600)
    lost = record("a", monitor="DP-2", at=[2000, 1300], size=[2400, 600])
    assert session.position(lost, snapshot, monitors) == (0, 480, 1920, 600)


def test_strings_are_safe_in_lua(session):
    assert session.lua('a "b" \\c\n') == '"a \\"b\\" \\\\c\\010"'


# ---- restore --------------------------------------------------------------

def snapshot_of(session, *windows, focused="2"):
    session.write(session.SNAPSHOT, json.dumps({
        "windows": list(windows), "focused_workspace": focused, "boot": "boot-0",
        "monitors": {"DP-1": {"x": 0, "y": 0, "w": 1920, "h": 1080, "active": focused}}}))


def test_restore_starts_places_and_focuses(session, tmp_path):
    switched_on(session)
    snapshot_of(session, record("google-chrome", "2", title="Mail"), record("google-chrome", "3", title="Docs"),
                record("kitty", "4", cwd=str(tmp_path), fullscreen=2, fullscreen_client=2, tmux=""))
    desk = session.desk
    desk.opens = {"google-chrome-stable": [("google-chrome", "Docs"), ("google-chrome", "Mail")],
                  "kitty": [("kitty", "shell")]}
    desk.window("signal", "special:f9")
    assert session.restore() == 0
    assert len(desk.started()) == 2
    where = {w["title"]: w["address"] for w in desk.windows}
    for ws, title in (("2", "Mail"), ("3", "Docs"), ("4", "shell")):
        assert (f'hl.dsp.window.move({{ workspace = "{ws}", follow = false, '
                f'window = "address:{where[title]}" }})') in desk.dispatched
    assert not any(where[""] in d for d in desk.dispatched)         # the scratchpad stays put
    assert (f'hl.dsp.window.fullscreen_state({{ internal = 2, client = 2, action = "set", '
            f'window = "address:{where["shell"]}" }})') in desk.dispatched
    assert desk.dispatched[-1] == 'hl.dsp.focus({ workspace = "2" })'
    assert "enabled = false" in desk.evals[-1]                      # the temporary rule is gone


def test_a_window_that_was_already_there_is_never_taken(session):
    switched_on(session)
    snapshot_of(session, record("signal", "3"))
    old = session.desk.window("signal", "special:f9")
    session.desk.opens = {"signal-desktop": [("signal", "Signal")]}
    session.restore()
    assert len(session.desk.started()) == 1
    assert not any(f'address:{old["address"]}"' in d for d in session.desk.dispatched)


def test_a_terminal_opened_by_hand_meanwhile_is_not_taken(session, monkeypatch):
    switched_on(session)
    snapshot_of(session, record("signal", "1"), record("kitty", "3", tmux=""))
    desk, mine = session.desk, []
    desk.opens = {"signal-desktop": [("signal", "Signal")], "kitty": [("kitty", "restored")]}
    launch = session.launch

    def launch_and_type(argv, workspace):
        launch(argv, workspace)
        if argv[0] == "signal-desktop":
            mine.append(desk.window("kitty", 7, "mine"))

    monkeypatch.setattr(session, "launch", launch_and_type)
    session.restore()
    assert not any(f'address:{mine[0]["address"]}"' in d for d in desk.dispatched)


def test_no_monitor_yet_leaves_restore_for_the_next_pass(session):
    switched_on(session)
    snapshot_of(session, record("signal"))
    session.desk.monitors = []
    assert session.restore() == 1
    assert not session.claimed() and session.desk.dispatched == []


def test_a_second_run_starts_nothing(session):
    switched_on(session)
    snapshot_of(session, record("signal"))
    session.desk.opens = {"signal-desktop": [("signal", "Signal")]}
    session.restore()
    session.desk.windows = []
    session.restore()
    assert len(session.desk.started()) == 1


@pytest.mark.parametrize("why", ["off", "windows open", "claimed"])
def test_restore_holds_back(session, why):
    snapshot_of(session, record("signal"))
    if why != "off":
        switched_on(session)
    if why == "windows open":
        session.desk.window("org.kde.dolphin")
    if why == "claimed":
        session.claim()
    session.restore()
    assert session.desk.dispatched == [] and session.claimed()


def test_dry_run_starts_nothing_and_claims_nothing(session, capsys):
    switched_on(session)
    snapshot_of(session, record("signal"), record("mystery"))
    assert session.main(["restore", "--dry-run"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["would_restore"] and plan["start"][0]["command"] == ["signal-desktop", "--"]
    assert plan["skipped"][0]["class"] == "mystery"
    assert session.desk.dispatched == [] and not session.claimed()


def test_an_app_that_never_shows_is_reported_and_the_rest_goes_on(session, capsys):
    switched_on(session)
    snapshot_of(session, record("org.kde.dolphin"), record("signal"))
    session.desk.opens = {"signal-desktop": [("signal", "Signal")]}
    session.restore()
    assert "restored 1 windows" in capsys.readouterr().out
    assert any(c[0] == "notify-send" and "org.kde.dolphin" in c[-1] for c in session.commands)


def test_a_user_who_changed_workspace_is_left_there(session):
    session.finish_focus({"focused_workspace": "2"}, [], {"id": 1, "name": "1"}, False)
    assert session.desk.dispatched
    session.desk.dispatched.clear()
    session.desk.active = 7
    session.finish_focus({"focused_workspace": "3"}, [], {"id": 1, "name": "1"}, False)
    assert session.desk.dispatched == []
    session.desk.focused = {"address": "0xabc"}          # their own window, same workspace
    session.finish_focus({"focused_workspace": "3"}, [], {"id": 7, "name": "7"}, False)
    assert session.desk.dispatched == []


def test_tmux_is_started_and_awaited_before_terminals(session, monkeypatch):
    save = session.DATA / "tmux/resurrect"
    save.mkdir(parents=True)
    (save / "last").write_text("pane\twork\t1\n")
    monkeypatch.setattr(session.time, "sleep", lambda _: None)
    calls = []

    def run(*cmd, timeout=5):
        calls.append(cmd[1])
        if cmd[1] == "list-sessions" or (cmd[1] == "has-session" and calls.count("has-session") < 3):
            return None
        return ""

    monkeypatch.setattr(session, "run", run)
    session.prepare_tmux({"work", "new-one"})
    assert calls == ["list-sessions", "new-session", "has-session", "has-session", "has-session"]
    calls.clear()
    session.prepare_tmux({"new-one"})            # nothing for resurrect to bring back
    assert calls == []
