"""The page of one program: what it opens, its notifications, how it starts,
its windows, and what it may do as administrator.

Everything is read in `read` (off the main loop); `groups` only makes rows of it.
"""
from __future__ import annotations

import json
import os
import re
import stat
import subprocess
from pathlib import Path
from xml.etree import ElementTree

from . import defaults, store
from .pages import Row, answer, notes, notes_set, NOTES

RULES_FILE = "/etc/polkit-1/rules.d/45-blackwall.rules"
#: What the owner can say about one action, in the words of polkit.
SAYS = {"ask": "AUTH_ADMIN", "never": "NO", "free": "YES"}
OPTIONS = [("usual", "As it comes"), ("ask", "Always ask the password"), ("free", "Without password"), ("never", "Never")]
PLACES = [("", "As usual"), ("float", "Floating"), ("tile", "In the row"), ("max", "Maximized"), ("full", "Full screen")]
STARTS = [("", "As usual"), ("float", "Floating"), ("row", "In the row"), ("max", "Maximized"), ("full", "Full screen")]
SPACES = [("", "Any workspace")] + [(str(n), f"Workspace {n}") for n in range(1, 11)]


# ---- what the program may do as administrator ------------------------------
def actions(xml: str) -> list[dict]:
    """The actions of one polkit file: id, words, and whether it asks a person sitting here."""
    out = []
    for one in ElementTree.fromstring(xml).iter("action"):
        words = next((d.text for d in one.findall("description") if not d.attrib), "") or one.get("id")
        usual = one.findtext("defaults/allow_active") or "no"
        out.append({"id": one.get("id"), "words": words.strip(), "usual": usual})
    return out


def usually(level: str) -> str:
    return {"yes": "Needs no password", "no": "Not allowed"}.get(level, "Asks the password" + (" once in a while" if level.endswith("_keep") else ""))


def rules_text(chosen: dict[str, str], user: str) -> str:
    """The rules file. Names go in as JSON, so nothing in them can become a rule."""
    kept = {k: SAYS[v] for k, v in sorted(chosen.items()) if v in SAYS and re.fullmatch(r"[A-Za-z0-9._-]+", k)}
    return ("// Written by the System window: programs, one program, administrator rights.\n"
            f"var blackwall = {json.dumps(kept, indent=1)};\n"
            "polkit.addRule(function(action, subject) {\n"
            "    if (!Object.prototype.hasOwnProperty.call(blackwall, action.id)) return;\n"
            f"    if (subject.user != {json.dumps(user)} || !subject.local || !subject.active) return;\n"
            "    return polkit.Result[blackwall[action.id]];\n"
            "});\n")


def allow(action: str, how: str) -> tuple[bool, str]:
    """polkit reads the file by itself; writing it asks for the password."""
    chosen = {k: v for k, v in (store.load().get("rights") or {}).items() if v in SAYS} | {action: how}
    done = subprocess.run(["pkexec", "tee", RULES_FILE], input=rules_text(chosen, os.environ.get("USER", "")), text=True, capture_output=True)
    if done.returncode:
        return False, "Not changed: the password was not given"
    store.save("rights", action, None if how == "usual" else how)
    return True, ""


def special(path: str) -> str:
    """Why a file runs with more rights than whoever starts it, or nothing."""
    try:
        mode = os.stat(path).st_mode
        if stat.S_ISREG(mode) and mode & stat.S_ISUID:
            return "Always runs as administrator"
        if stat.S_ISREG(mode) and "security.capability" in os.listxattr(path):
            return "Has some rights of the administrator"
    except OSError:
        pass
    return ""


# ---- reading ---------------------------------------------------------------
def out(*cmd) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL, env=os.environ | {"LC_ALL": "C"}).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def program(app: str):
    from gi.repository import Gio
    return next((a for a in Gio.AppInfo.get_all() if a.get_id() == app), None)


def app_of(package: str) -> str:
    """The app menu entry a package brings, if it has one to show."""
    from gi.repository import Gio
    shown = {a.get_id() for a in Gio.AppInfo.get_all() if a.should_show()}
    names = [Path(f).name for f in out("pacman", "-Qlq", package).splitlines() if f.startswith("/usr/share/applications/") and f.endswith(".desktop")]
    return min((n for n in names if n in shown), key=len, default="")


def services(files: list[str]) -> list[dict]:
    found = []
    for scope, folder in (("system", "/usr/lib/systemd/system/"), ("user", "/usr/lib/systemd/user/")):
        for path in files:
            name = path.removeprefix(folder)
            if path.startswith(folder) and name.endswith((".service", ".socket", ".timer")) and "/" not in name and "@" not in name:
                state = out("systemctl", f"--{scope}", "is-enabled", name).strip()
                if state in ("enabled", "disabled"):
                    found.append({"name": name, "scope": scope, "on": state == "enabled"})
    return found


def read(app: str = "", package: str = "") -> dict:
    app = app or app_of(package)
    info = program(app) if app else None
    path = info.get_filename() if info else ""
    if path and not path.startswith("/usr/") and (Path("/usr/share/applications") / app).exists():
        path = f"/usr/share/applications/{app}"         # the rice's own entry over the one of the package
    package = package or (out("pacman", "-Qqo", path).split() or [""])[0] if path or package else ""
    files = out("pacman", "-Qlq", package).splitlines() if package else []
    about = dict(re.findall(r"^(Version|Installed Size)\s*: (.*)$", out("pacman", "-Qi", package), re.M)) if package else {}
    rights = []
    for f in files:
        if f.startswith("/usr/share/polkit-1/actions/") and f.endswith(".policy"):
            try:
                rights += actions(Path(f).read_text())
            except (OSError, ElementTree.ParseError):
                pass
    name = info.get_display_name() if info else package
    stem = app.removesuffix(".desktop")
    windows = sorted({n for n in (info.get_startup_wm_class() if info else "", stem, stem.rsplit(".", 1)[-1] if stem.count(".") > 1 else "") if n})
    spoke = [a["app"] for a in answer("quiet", "apps", "all").get("list", [])]
    same = {name.lower(), package.lower(), stem.lower()}
    return {
        "app": app, "package": package, "name": name, "windows": windows, "version": about.get("Version", ""), "size": about.get("Installed Size", ""),
        "opens": {k: defaults.now(k) == app for k in defaults.of(app)} if app else {},
        "speaks": next((s for s in spoke if s.lower() in same), name), "silenced": answer("quiet", "silenced").get("list", []),
        "root": [(f, why) for f in files if f.startswith(("/usr/bin/", "/usr/lib/")) and (why := special(f))],
        "rights": rights, "services": services(files), "kept": store.load(),
    }


# ---- the rows --------------------------------------------------------------
def start_with(one: dict, **change) -> tuple[bool, str]:
    """Add the program to the ones that open at login, or change how it does."""
    apps = [a for a in store.load().get("start", {}).get("list", [])]
    mine = next((a for a in apps if a["id"] == one["app"]), None)
    if change.get("on") is False:
        return store.set_start([a for a in apps if a is not mine])
    change.pop("on", None)
    if mine:
        mine.update(change)
    else:
        apps.append({"id": one["app"], "name": one["name"], "names": one["windows"]} | change)
    return store.set_start(apps)


def window_rule(one: dict, kind: str, what: str) -> tuple[bool, str]:
    """`kind` is "ws" or "how": a program has one of each at most."""
    def same(rule):
        return rule["class"] in one["classes"] and (rule["what"].startswith("ws:") if kind == "ws" else rule["what"] in ("float", "tile", "max", "full"))
    rules = [r for r in store.load().get("rules", {}).get("list", []) if not same(r)]
    return store.set_rules(rules + ([{"class": one["classes"][0], "what": f"ws:{what}" if kind == "ws" else what}] if what else []))


def groups(one: dict) -> list[tuple[str, list[Row]]]:
    found = [("", [Row("info", title, get=lambda f, v=value: v) for title, value in
                   (("Package", one["package"]), ("Version", one["version"]), ("Size", one["size"])) if value])]
    if one["app"]:
        if one["opens"]:
            found.append(("Opens by default", [Row("items", "", options=lambda f: [
                (defaults.KINDS[k][0], "", "This program" if mine else [("Use this one", lambda k=k: defaults.choose(k, one["app"]))])
                for k, mine in one["opens"].items()])]))
        found.append(("Notifications", [Row("list", "From this program", get=lambda f: notes(one["speaks"], one["silenced"]),
                                            set=lambda v: notes_set(one["speaks"], v), options=NOTES)]))
        starts = next((a for a in one["kept"].get("start", {}).get("list", []) if a["id"] == one["app"]), None)
        rows = [Row("switch", "Open at login", get=lambda f: bool(starts), set=lambda on: start_with(one, on=on))]
        if starts:
            rows += [Row("list", "On", get=lambda f: starts.get("ws", ""), set=lambda v: start_with(one, ws=v), options=SPACES),
                     Row("list", "How", get=lambda f: starts.get("how", ""), set=lambda v: start_with(one, how=v), options=STARTS)]
        found.append(("After a restart", rows))
        # The class of an open window is the sure one; otherwise what the program says of itself.
        real = {w.lower(): w for w in store.classes()}
        one["classes"] = [real[w.lower()] for w in one["windows"] if w.lower() in real] + one["windows"]
        rules = [r["what"] for r in one["kept"].get("rules", {}).get("list", []) if r["class"] in one["classes"]]
        found.append(("Its windows", [
            Row("list", "Open on", get=lambda f: next((r[3:] for r in rules if r.startswith("ws:")), ""), set=lambda v: window_rule(one, "ws", v), options=SPACES),
            Row("list", "Open", get=lambda f: next((r for r in rules if r in ("float", "tile", "max", "full")), ""),
                set=lambda v: window_rule(one, "how", v), options=PLACES)]))
    rows = [Row("info", f, why, get=lambda f: "") for f, why in one["root"]]
    chosen = one["kept"].get("rights") or {}
    rows += [Row("list", r["words"], f"{usually(r['usual'])}. {r['id']}", get=lambda f, r=r: chosen.get(r["id"], "usual"),
                 set=lambda v, r=r: allow(r["id"], v), options=OPTIONS) for r in one["rights"]]
    found.append(("Rights of the administrator", rows or [Row("items", "It never asks for them", options=lambda f: [])]))
    if one["services"]:
        found.append(("Runs in the background", [
            Row("switch", s["name"], "For the whole computer; asks the password" if s["scope"] == "system" else "Only for you",
                get=lambda f, s=s: s["on"], set=lambda on, s=s: store.run(
                    "systemctl", f"--{s['scope']}", "enable" if on else "disable", "--now", s["name"], timeout=60)) for s in one["services"]]))
    return found
