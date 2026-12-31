"""What the System window shows: looking after the machine, and its tools.

The same rows as the Settings pages. Settings changes how things are; this
does things. Work that asks questions or needs the password runs in a terminal.
"""
from __future__ import annotations

import json
import platform
import re
import shutil
import sys
import time
from pathlib import Path

from . import pages, store
from .pages import Page, Row, facts, pictures, spawn  # noqa: F401 - facts is part of what a window asks for

TITLE = "System"
PICTURES = {"home": "home", "apps": "apps", "restore": "history", "health": "health", "tools": "tools", "power": "power"}
REFRESH = True          # read again when the window comes back to the front: a terminal may be done
ENTER = True            # Enter in the search presses the first button found
HOME = Path.home()
S = store.SCRIPTS
#: Pages that became one, and how it is shown then.
ALIAS = {"update": ("apps", "updates"), "mine": ("apps", "installed")}
UPDATES = store.STATE / "updates.json"


def everything(_options) -> list:
    return []


def job(*args):
    """In a terminal, which stays open until Enter."""
    return lambda *_: spawn("kitty", "--class", "blackwall-job", "--title", "System", "env", "START_TMUX=0",
                            S / "blackwall-system", *args, "--wait")


def terminal(*cmd):
    return lambda *_: spawn("kitty", "--class", "blackwall-job", "--title", "System", "env", "START_TMUX=0", *cmd)


def opens(*cmd):
    return lambda *_: spawn(*cmd)


def _json(*args, timeout: float = 60) -> list:
    ok, said = store.run(S / "blackwall-system", *args, timeout=timeout)
    try:
        return json.loads(said) if ok else []
    except ValueError:
        return []


def updates(fresh: bool = False) -> dict:
    """Asking the servers takes seconds, so an answer is good for half an hour
    unless packages were installed since."""
    try:
        old = json.loads(UPDATES.read_text())
        changed = Path("/var/lib/pacman/local").stat().st_mtime
        if not fresh and time.time() - old["at"] < 1800 and old["at"] > changed:
            return old
    except (OSError, ValueError, KeyError, TypeError):
        pass
    now = {"at": time.time(), "list": _json("pending", "--json", timeout=200)}
    store.write(UPDATES, json.dumps(now))
    return now


def machine() -> dict:
    disk = shutil.disk_usage("/")
    up = int(float(Path("/proc/uptime").read_text().split()[0]))
    days, hours, minutes = up // 86400, up % 86400 // 3600, up % 3600 // 60
    return {
        "name": platform.node(), "kernel": platform.release(),
        "up": (f"{days} d " if days else "") + (f"{hours} h " if hours else "") + f"{minutes} min",
        "disk": f"{disk.free / 1e9:.0f} GB free of {disk.total / 1e9:.0f}",
        "packages": sum(1 for p in Path("/var/lib/pacman/local").iterdir() if p.is_dir()),
    }


def saved() -> list[tuple[str, str]]:
    """The rice's own snapshots, newest first."""
    lines = store.script("snapshot", "list", timeout=20)[1].splitlines()
    found = [m.groups() for line in lines if (m := re.match(r"^(\d{4}-\d\d-\d\dT\d\d-\d\d-\d\d)\s+(.*)$", line))]
    return found[::-1]


def memories() -> list[dict]:
    """What the local AI remembered and has not needed for a month. Nothing where there is no local AI."""
    if not (ai := shutil.which("ai", path=f"{HOME}/.local/bin")):
        return []
    ok, said = store.run(ai, "--memories", "unused", "--json", timeout=20)
    try:
        return json.loads(said) if ok else []
    except ValueError:
        return []


COMMON = {"machine": machine}
ONLY = {
    "home": {"updates": updates, "health": lambda: _json("health", "--json"), "saved": saved},
    "restore": {"saved": saved},
    "power": {"kept": store.load, "idle": store.idle_times},
    "health": {"health": lambda: _json("health", "--json"), "numbers": lambda: _json("metrics", "--json"),
               "projects": lambda: _json("projects"), "memories": memories},
}


def go(page: str):
    """A button that opens another page of this window."""
    work = lambda *_: (True, "")
    work.page = page
    return work


def looks(f):
    """The overview: one line per thing to look after."""
    if "updates" in f:
        n = len(f["updates"].get("list", []))
        yield (f"{n} update{'s wait' if n > 1 else ' waits'}" if n else "Everything is up to date"), "Arch, the AUR", [("Open", go("update"))]
    if "health" in f:
        n = len(f["health"])
        yield (f"{n} thing{'s need' if n > 1 else ' needs'} a look" if n else "Nothing is wrong"), ", ".join(p["what"] for p in f["health"][:3]), \
            [("Open", go("health"))]
    if f.get("saved"):
        yield "Last save of the rice", when(f["saved"][0][0]), [("Open", go("restore"))]


def when(stamp: str) -> str:
    return time.strftime("%a %d %b %Y, %H:%M", time.strptime(stamp, "%Y-%m-%dT%H-%M-%S"))


def leftovers(f):
    found = f["numbers"]["leftovers"]
    if found:
        yield f"{sum(one['bytes'] for one in found) / 1e9:.1f} GB", "Only what comes back by itself; each part asks first", [("Clean", job("clean"))]
    for one in found:
        yield one["what"], "", f"{one['bytes'] / 1e9:.1f} GB" if one["bytes"] >= 1e9 else f"{one['bytes'] / 1e6:.0f} MB"


def forgotten(f):
    """Each one goes on its own click; nothing is deleted by age alone."""
    ai = HOME / ".local/bin/ai"
    old = f.get("memories", [])
    if len(old) > 1:
        yield f"{len(old)} memories", "Not used for 30 days", [("Forget all", opens(ai, "--forget", *(one["id"] for one in old)))]
    for one in old:
        yield one["text"], f"Saved {time.strftime('%d %b %Y', time.localtime(one['at']))}, used {one.get('times', 0)} times", [("Forget", opens(ai, "--forget", one["id"]))]


def behind(f):
    for one in f["projects"]:
        yield one["name"], (f"{one['new']} new. Safe to pull" if one["safe"] else f"{one['new']} new. Not safe: {one['why']}") + f"   {one['branch']}", \
            ([("Pull", job("pull", one["path"]))] if one["safe"] else []) + [("Shell", shell(one["path"]))]


def shell(folder: str):
    """fish in a folder, without tmux around it."""
    return lambda *_: spawn("kitty", "--class", "blackwall-job", "--title", Path(folder).name, "--directory", folder, "env", "START_TMUX=0", "fish")


def problems(f):
    for one in f["health"]:
        if one["what"].endswith("need pulling"):
            continue                        # not a fault of the machine; a list of its own
        fix = [(one["fix_name"][:1].upper() + one["fix_name"][1:], job("fix", one["what"]))] if one["fix"] else ""
        yield one["what"], one["more"], fix


def tool(title, hint, *cmd, words="", picture=""):
    return Row("button", title, hint, set=opens(*cmd), options="Start", words=words, picture=picture and f"blackwall-{picture}")


def programs(window):
    from .programs import Programs          # here, so that the pages can be read without GTK
    return Programs(window, sys.modules[__name__])


DOES = [("sleep", "Sleep"), ("lock", "Lock"), ("off", "Shut down"), ("nothing", "Nothing")]


def event(name: str, usual: str, title: str, hint: str = "", options=DOES, words="") -> Row:
    return Row("list", title, hint, get=lambda f: f["kept"].get("events", {}).get(name, usual),
               set=lambda v: store.set_event(name, None if v == usual else v), options=options, words=words)


def power_events(f, laptop: bool) -> list:
    """What happens by itself, and what the buttons of the machine do."""
    found = [("The power button", [
        event("button", "off", "When it is pressed", "Held for some seconds it always cuts the power", [*DOES[:3], ("menu", "Ask what to do"), DOES[3]])])]
    if laptop:
        found = [("Closing the lid", [
            event("lid_battery", "sleep", "On battery"),
            event("lid_charger", "sleep", "On the charger"),
            event("lid_screen", "nothing", "With another screen connected", "Nothing keeps working on that screen", [DOES[3], *DOES[:3]]),
            Row("info", "While “keep awake” is on", "It only locks", get=lambda f: ""),
        ])] + found + [("An empty battery", [
            event("empty", "nothing", "At 5%", "Untouched, the system shuts itself down at 2%", [("nothing", "Only tell me"), *DOES[:1], DOES[2]]),
        ]), ("When nobody touches it", [
            Row("slider", "Dim the screen, on battery", "Minutes; 0 is never", hi=60, step=0.5, **pages.minutes("dim")),
            Row("slider", "Lock, on battery", lo=1, hi=120, step=0.5, **pages.minutes("lock_battery")),
            Row("slider", "Sleep, on battery", "0 is never", hi=240, step=1, **pages.minutes("sleep")),
            Row("slider", "Lock, on the charger", lo=1, hi=240, step=1, **pages.minutes("lock_charger")),
            Row("slider", "Sleep, on the charger", "0 is never", hi=480, step=5, **pages.minutes("sleep_charger")),
        ])]
    else:
        found.append(("When nobody touches it", [Row("slider", "Lock", lo=1, hi=240, step=1, **pages.minutes("lock_charger"))]))
    return found


def build(laptop: bool) -> list[Page]:
    T = S / "blackwall-tools"
    return [
        Page("home", "\U000f0379", "Overview", [], more=lambda f: [
            ("Look after it", [Row("items", "", options=looks)]),
            ("This computer", [
                Row("info", "Name", get=lambda f: f["machine"]["name"]),
                Row("info", "Linux", get=lambda f: f["machine"]["kernel"]),
                Row("info", "Running for", get=lambda f: f["machine"]["up"]),
                Row("info", "Storage", get=lambda f: f["machine"]["disk"]),
                Row("info", "Packages", get=lambda f: f["machine"]["packages"]),
            ]),
            ("More", [
                Row("button", "Settings", "Look, windows, sound, network and shortcuts", options="Open",
                    set=opens(S / "blackwall-settings")),
                Row("button", "How everything works", "The guide to this desktop", options="Read",
                    set=terminal(HOME / ".local/bin/leaf", S.parent / "docs/cheatsheet.md")),
            ]),
        ]),
        Page("apps", "\U000f03d7", "Programs", [
            ("", [Row("button", "Install, remove and update programs", "Arch and the AUR", set=go("apps"), options="Open",
                      words="install remove uninstall delete update upgrade package app program arch aur search")]),
        ], whole=programs),
        Page("restore", "\U000f006f", "Restore", [
            ("From the snapshots", [
                Row("button", "One file or folder", "Any earlier version, also of something deleted", set=job("restore", "file"),
                    options="Pick", words="undo back"),
                Row("button", "All system files", "Back to how they were; your own files stay", set=job("restore", "system"),
                    options="Pick", words="undo back rollback"),
            ]),
        ], more=lambda f: [("The rice, as it was", [Row("items", "Nothing saved yet", options=lambda f: [
            (when(stamp), about, [("Bring back", job("restore", "rice", stamp))]) for stamp, about in f["saved"][:40]])])]),
        Page("health", "\U000f04d9", "Health", [], more=lambda f: [
            ("Now", [Row("tiles", "", options=lambda f: f["numbers"]["metrics"])]),
            ("Needs a look", [Row("items", "Nothing is wrong", options=problems)]),
            ("Can be cleaned", [Row("items", "Nothing worth cleaning", options=leftovers)]),
            *([("What the AI remembered and no longer uses", [Row("items", "", options=forgotten)])] if f.get("memories") else []),
            ("Projects behind their server", [Row("items", "All are up to date", options=behind)])]),
        Page("tools", "\U000f1064", "Tools", [
            ("From the screen", [
                tool("Colour from the screen", "Click a spot; its code is copied", T, "colour", words="picker", picture="picker"),
                tool("Text or QR code from the screen", "Select a part; the text is copied", S / "blackwall-shot", "region", "--ocr", picture="screenshot"),
                tool("Emoji", "", T, "emoji", picture="emoji"),
                tool("Clipboard history", "", S / "blackwall-clip", picture="clipboard"),
            ]),
            ("Sound", [
                tool("Recorder", "The microphone, the computer, or both; cut and clean it", S / "blackwall-recorder", words="record sound voice audio", picture="recorder"),
            ]),
            ("Files", [
                tool("Make a picture or video smaller", "A copy, ready to paste", T, "shrink", words="compress shrink", picture="shrink"),
                tool("Send files", "To a phone or computer nearby", S / "blackwall-share", "send", words="localsend", picture="share"),
                tool("Shared folder", "One folder on all machines", S / "blackwall-share", "open", words="sync", picture="folder"),
            ]),
            ("Reminders", [
                tool("Reminders", "Set one, change one, see what is to come", S / "blackwall-reminders", words="timer alarm remind", picture="reminders"),
            ]),
            ("Websites", [
                tool("Website as an app", "In its own window, in the launcher", T, "webapp", picture="website"),
                tool("Remove a website app", "", T, "webapp-remove", picture="clean"),
            ]),
            ("The rice", [
                tool("Wallpaper", "Colours follow it", S / "rofi-paper", words="theme", picture="wallpaper"),
                Row("button", "Reload the rice", "Bar, panels and Hyprland read their files again", options="Reload",
                    set=opens("sh", "-c", f"hyprctl reload; {S.parent}/eww/scripts/reload; pkill -SIGUSR2 -x waybar")),
            ]),
        ]),
        Page("power", "\U000f0425", "Power", [], more=lambda f: power_events(f, laptop)),
    ]
