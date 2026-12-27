"""What the System window shows: looking after the machine, and its tools.

The same rows as the Settings pages. Settings changes how things are; this
does things. Work that asks questions or needs the password runs in a terminal.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import time
from pathlib import Path

from . import store
from .pages import Page, Row, facts, spawn  # noqa: F401 - facts is part of what a window asks for

TITLE = "System"
REFRESH = True          # read again when the window comes back to the front: a terminal may be done
ENTER = True            # Enter in the search presses the first button found
HOME = Path.home()
S = store.SCRIPTS
#: What was typed in the two search rows.
ASKED = {"apps": "", "mine": ""}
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


COMMON = {"machine": machine}
ONLY = {
    "home": {"updates": updates, "health": lambda: _json("health", "--json"), "saved": saved},
    "update": {"updates": updates},
    "apps": {"found": lambda: _json("search", ASKED["apps"]) if ASKED["apps"] else []},
    "mine": {"mine": lambda: _json("installed", "--json")},
    "restore": {"saved": saved},
    "health": {"health": lambda: _json("health", "--json")},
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


def problems(f):
    for one in f["health"]:
        fix = [(one["fix_name"][:1].upper() + one["fix_name"][1:], job("fix", one["what"]))] if one["fix"] else ""
        yield one["what"], one["more"], fix


def mine(f):
    words = ASKED["mine"].lower().split()
    hits = [p for p in f["mine"] if all(w in f"{p['name']} {p['about']}".lower() for w in words)]
    for p in hits[:60]:
        yield p["name"], f"{p['mb']:.0f} MB   {p['about']}", [("Remove", job("remove", p["name"]))]


def found(f):
    for p in f["found"]:
        yield p["name"], f"{p['from']}   {p['about']}", "Installed" if p["here"] else [("Install", job("install", p["name"]))]


def typed(key: str):
    def keep(text):
        ASKED[key] = str(text).strip()
        return True, ""
    return keep


def tool(title, hint, *cmd, words=""):
    return Row("button", title, hint, set=opens(*cmd), options="Start", words=words, leave=True)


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
                Row("button", "Settings", "Look, windows, sound, network and shortcuts", options="Open", leave=True,
                    set=opens(S / "blackwall-settings")),
                Row("button", "How everything works", "The guide to this desktop", options="Read",
                    set=terminal(HOME / ".local/bin/leaf", S.parent / "docs/cheatsheet.md")),
            ]),
        ]),
        Page("update", "\U000f06b0", "Updates", [
            ("", [Row("button", "Update everything", "Packages, the rice and the AI tools, with a snapshot first",
                      set=job("update"), options="Update", words="upgrade arch aur"),
                  Row("button", "Look again", "", set=lambda _v: (bool(updates(True)), ""), options="Check")]),
        ], more=lambda f: [("Waiting", [Row("items", "Everything is up to date", options=lambda f: [
            (p["name"], f"{p['old']}  to  {p['new']}", "Restart after" if p["restart"] else "")
            for p in f["updates"]["list"]])])]),
        Page("apps", "\U000f03d7", "Install", [
            ("", [Row("text", "Search Arch and the AUR", "Type a name or what it does, then Enter",
                      get=lambda f: ASKED["apps"], set=typed("apps"), words="install package program app"),
                  Row("button", "Browse the whole list", "In a terminal, several at once", set=job("install"), options="Browse")]),
        ], more=lambda f: [("Found", [Row("items", "Nothing has that name", options=found)])] if ASKED["apps"] else []),
        Page("mine", "\U000f01b4", "Remove", [
            ("", [Row("text", "Filter", "Programs you installed, largest first", get=lambda f: ASKED["mine"],
                      set=typed("mine"), words="remove uninstall delete package"),
                  Row("button", "Pick several", "In a terminal", set=job("remove"), options="Pick")]),
        ], more=lambda f: [("Installed", [Row("items", "Nothing has that name", options=mine)])]),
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
            ("", [Row("items", "Nothing is wrong", options=problems)])]),
        Page("tools", "\U000f1064", "Tools", [
            ("From the screen", [
                tool("Colour from the screen", "Click a spot; its code is copied", T, "colour", words="picker"),
                tool("Text or QR code from the screen", "Select a part; the text is copied", S / "blackwall-shot", "region", "--ocr"),
                tool("Emoji", "", T, "emoji"),
                tool("Clipboard history", "", S / "blackwall-clip"),
            ]),
            ("Files", [
                tool("Make a picture or video smaller", "A copy, ready to paste", T, "shrink", words="compress shrink"),
                tool("Send files", "To a phone or computer nearby", S / "blackwall-share", "send", words="localsend"),
                tool("Shared folder", "One folder on all machines", S / "blackwall-share", "open", words="sync"),
            ]),
            ("Reminders", [
                tool("Remind me", "20m tea, 15:30 call, tomorrow 9:00 bank", T, "remind", words="timer alarm"),
                tool("Reminders to come", "", T, "reminders"),
            ]),
            ("Websites", [
                tool("Website as an app", "In its own window, in the launcher", T, "webapp"),
                tool("Remove a website app", "", T, "webapp-remove"),
            ]),
            ("The rice", [
                tool("Wallpaper", "Colours follow it", S / "rofi-paper", words="theme"),
                Row("button", "Reload the rice", "Bar, panels and Hyprland read their files again", options="Reload",
                    set=opens("sh", "-c", f"hyprctl reload; {S.parent}/eww/scripts/reload; pkill -SIGUSR2 -x waybar")),
            ]),
        ]),
        Page("power", "\U000f0425", "Power", [
            ("", [
                Row("button", "Lock", "", set=opens("loginctl", "lock-session"), options="Lock", leave=True),
                Row("button", "Sleep", "", set=opens("systemctl", "suspend"), options="Sleep", leave=True, words="suspend"),
                tool("Log out, restart, shut down", "Asks which one", HOME / ".config/wlogout/launch", words="reboot off"),
            ]),
        ]),
    ]
