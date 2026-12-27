"""What the Settings app shows: pages, cards and rows, as plain data.

A row says what it is called, which control it wants, and how to read and
change the value. `opt` names a Hyprland option, which needs neither.
"""
from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import store


@dataclass
class Row:
    kind: str                       # switch slider choice list text button info
    title: str
    hint: str = ""
    opt: str = ""
    get: Callable[[dict], Any] | None = None
    set: Callable[[Any], Any] | None = None
    options: Any = ()               # [(value, label)] or a function giving them
    lo: float = 0
    hi: float = 100
    step: float = 1
    unit: str = ""
    words: str = ""                 # extra search words


@dataclass
class Page:
    key: str
    icon: str
    title: str
    groups: list[tuple[str, list[Row]]] = field(default_factory=list)


def spawn(*cmd):
    subprocess.Popen([str(c) for c in cmd], start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True, ""


def answer(name: str, *args) -> dict:
    ok, out = store.script(name, *args)
    try:
        data = json.loads(out) if ok else {}
        return data if isinstance(data, dict) else {"list": data}
    except ValueError:
        return {}


def facts() -> dict:
    """Everything the pages read, asked once each time a page opens."""
    return {
        "power": answer("power", "status"),
        "audio": answer("audio", "status"),
        "sinks": answer("audio", "sinks").get("list", []),
        "sources": answer("audio", "sources").get("list", []),
        "share": answer("share", "status"),
        "reopen": answer("reopen", "status"),
        "dnd": store.script("quiet", "dnd-state")[1] == "true",
        "night": store.run("pgrep", "-x", "hyprsunset")[0],
        "hypr": {d["name"]: d for d in store.descriptions()},
        "chosen": store.load().get("hypr", {}),
    }


def power(*path):
    def read(f):
        node = f["power"]
        for step in path:
            node = node.get(step) if isinstance(node, dict) else None
        return node
    return read


def tell(name, *args):
    return lambda value: store.script(name, *args, str(value))


def toggle(name, *args):
    return lambda _value: store.script(name, *args)


def devices(key):
    return lambda f: [(d.get("name"), d.get("desc") or d.get("description") or d.get("name")) for d in f[key]]


def default_device(key):
    return lambda f: next((d.get("name") for d in f[key] if d.get("default") or d.get("active")), None)


LAYOUTS = [("us,ge", "English, Georgian"), ("us,ru", "English, Russian"),
           ("us,ge,ru", "English, Georgian, Russian"), ("us", "English")]
SWITCH = [("grp:ctrl_alt_k_toggle", "Ctrl+Alt+K"), ("grp:alt_shift_toggle", "Alt+Shift"),
          ("grp:win_space_toggle", "Super+Space"), ("grp:caps_toggle", "Caps Lock")]


def build(laptop: bool) -> list[Page]:
    pages = [
        Page("look", "\U000f03d8", "Look", [
            ("Windows", [
                Row("slider", "Space between windows", opt="general:gaps_in", hi=30, unit=" px"),
                Row("slider", "Space at the screen edge", opt="general:gaps_out", hi=60, unit=" px"),
                Row("slider", "Border", opt="general:border_size", hi=8, unit=" px"),
                Row("slider", "Round corners", "Panels keep 22, so other values look less even",
                    opt="decoration:rounding", hi=40, unit=" px"),
                Row("switch", "Shadows", opt="decoration:shadow:enabled"),
                Row("slider", "Shadow size", opt="decoration:shadow:range", hi=60),
                Row("switch", "Dim the windows not in use", opt="decoration:dim_inactive"),
                Row("slider", "How much to dim them", opt="decoration:dim_strength", hi=1, step=0.05),
            ]),
            ("Blur behind panels", [
                Row("switch", "Blur", opt="decoration:blur:enabled"),
                Row("slider", "Strength", opt="decoration:blur:size", lo=1, hi=20),
                Row("slider", "Smoothness", "More passes look softer and use more power",
                    opt="decoration:blur:passes", lo=1, hi=6),
            ]),
            ("Motion", [
                Row("switch", "Animations", opt="animations:enabled"),
            ]),
            ("Wallpaper", [
                Row("button", "Wallpaper", "Every colour in the system follows it", options="Choose",
                    set=lambda _: spawn(store.SCRIPTS / "rofi-paper"), words="theme colour color background"),
            ]),
        ]),
        Page("windows", "\U000f05b2", "Windows", [
            ("New windows", [
                Row("choice", "Arrange", "In a row that scrolls sideways, or floating freely",
                    get=power("windows"), set=tell("power", "windows"),
                    options=[("scroll", "Row"), ("float", "Float")]) if laptop else
                Row("info", "Arrange", get=lambda f: "Floating"),
                Row("slider", "Column width", "Part of the screen a new column takes",
                    opt="scrolling:column_width", lo=0.25, hi=1, step=0.005),
                Row("switch", "One window fills the screen", opt="scrolling:fullscreen_on_one_column"),
            ]),
            ("Focus", [
                Row("choice", "Window in use follows the mouse", opt="input:follow_mouse",
                    options=[(0, "Click"), (1, "Hover"), (2, "Loose")]),
                Row("switch", "Resize by dragging the border", opt="general:resize_on_border"),
                Row("switch", "Snap floating windows", opt="general:snap:enabled"),
                Row("switch", "A program asking for attention gets it", opt="misc:focus_on_activate"),
            ]),
        ]),
        Page("input", "\U000f030c", "Keyboard & pointer", [
            ("Keyboard", [
                Row("list", "Languages", opt="input:kb_layout", options=LAYOUTS),
                Row("list", "Switch language with", opt="input:kb_options", options=SWITCH),
                Row("slider", "Repeat speed", opt="input:repeat_rate", lo=10, hi=80, unit="/s"),
                Row("slider", "Repeat starts after", opt="input:repeat_delay", lo=150, hi=1000, step=10, unit=" ms"),
                Row("switch", "Num Lock on at start", opt="input:numlock_by_default"),
            ]),
            ("Mouse", [
                Row("slider", "Speed", opt="input:sensitivity", lo=-1, hi=1, step=0.05),
                Row("choice", "Acceleration", opt="input:accel_profile",
                    options=[("", "Device"), ("adaptive", "Adaptive"), ("flat", "Flat")]),
                Row("switch", "Left-handed", opt="input:left_handed"),
                Row("slider", "Hide the pointer after", "0 keeps it visible",
                    opt="cursor:inactive_timeout", hi=30, unit=" s"),
            ]),
        ]),
        Page("sound", "\U000f057e", "Sound", [
            ("Devices", [
                Row("list", "Play through", get=default_device("sinks"), set=tell("audio", "set-sink"),
                    options=devices("sinks"), words="speaker headphones output"),
                Row("list", "Record from", get=default_device("sources"), set=tell("audio", "set-source"),
                    options=devices("sources"), words="microphone input"),
            ]),
        ]),
        Page("notify", "\U000f009a", "Notifications", [
            ("", [
                Row("switch", "Do not disturb", "Nothing pops up; the list still collects it",
                    get=lambda f: f["dnd"],
                    set=lambda on: store.script("quiet", "dnd", "on" if on else "off")),
                Row("button", "Silence an app", options="Choose",
                    set=lambda _: spawn(store.SCRIPTS / "blackwall-quiet", "pick")),
            ]),
        ]),
        Page("start", "\U000f0425", "Start & sharing", [
            ("After a restart", [
                Row("switch", "Open my apps again", "Same workspaces, places and tmux sessions",
                    get=lambda f: bool(f["reopen"].get("on", f["reopen"].get("enabled"))),
                    set=lambda on: store.script("reopen", "on" if on else "off")),
            ]),
            ("Projects", [
                Row("switch", "Pull new commits by itself", "Otherwise you are only told about them",
                    get=power("autopull"), set=toggle("power", "autopull", "toggle")),
            ]),
            ("Shared folder", [
                Row("choice", "Keep in step with the other machines", "~/Downloads/shared",
                    get=lambda f: f["share"].get("sync") or f["share"].get("mode"), set=tell("share", "sync"),
                    options=[("both", "Both ways"), ("send", "Send"), ("receive", "Receive"), ("off", "Off")]),
            ]),
        ]),
        Page("all", "\U000f0493", "Everything else", []),
    ]
    if laptop:
        pages[2].groups.append(("Touchpad", [
            Row("switch", "Natural scrolling", "The page follows the fingers", opt="input:touchpad:natural_scroll"),
            Row("switch", "Tap to click", opt="input:touchpad:tap_to_click"),
            Row("switch", "Off while typing", opt="input:touchpad:disable_while_typing"),
            Row("slider", "Scroll speed", opt="input:touchpad:scroll_factor", lo=0.1, hi=3, step=0.1),
        ]))
        pages.insert(1, Page("display", "\U000f0379", "Display", [
            ("Built-in screen", [
                Row("choice", "Size of everything", get=power("scale"), set=tell("power", "scale"),
                    options=[("1.25", "Small"), ("1.5", "Medium"), ("2", "Large")], words="scale zoom"),
                Row("choice", "Refresh rate", "Automatic is 60 on battery and 120 on the charger",
                    get=power("refresh"), set=tell("power", "refresh"),
                    options=[("auto", "Automatic"), ("60", "60 Hz"), ("120", "120 Hz")]),
                Row("choice", "Effects", "Calm draws less and saves battery",
                    get=power("effects"), set=tell("power", "effects"),
                    options=[("auto", "Automatic"), ("rich", "Rich"), ("calm", "Calm")]),
            ]),
        ]))
        pages.insert(4, Page("power", "\U000f0079", "Power & battery", [
            ("Now", [
                Row("info", "Battery", get=lambda f: "{percent}%, {status}".format(**f["power"]["battery"]).lower()
                    if f["power"].get("battery") else "unknown"),
                Row("info", "Battery health", get=lambda f: f"{f['power'].get('battery', {}).get('health', '?')}%"),
                Row("info", "RTX", get=lambda f: "awake" if f["power"].get("rtx", {}).get("awake") else "asleep"),
            ]),
            ("Performance", [
                Row("choice", "Mode", get=power("mode"), set=tell("power", "mode"),
                    options=[("quiet", "Quiet"), ("balanced", "Balanced"), ("turbo", "Turbo")]),
                Row("choice", "Local AI", get=power("ai", "policy"), set=tell("power", "ai"),
                    options=[("demand", "When needed"), ("keep", "Keep loaded")]),
                Row("switch", "Keep awake", "No sleep while this is on",
                    get=power("awake"), set=toggle("power", "awake", "toggle")),
            ]),
            ("Battery care", [
                Row("choice", "Charge to", "100% is for the next charge only",
                    get=lambda f: str(f["power"].get("battery", {}).get("limit")), set=tell("power", "charge"),
                    options=[("80", "80%"), ("100", "100%")]),
            ]),
            ("Keyboard light", [
                Row("choice", "Colour", get=power("keys"), set=tell("power", "keyboard"),
                    options=[("wallpaper", "Wallpaper"), ("white", "White")]),
            ]),
            ("Login", [
                Row("switch", "Straight to the desktop", "After the disk password",
                    get=power("autologin"), set=toggle("power", "autologin", "toggle")),
            ]),
        ]))
    return pages


SECTIONS = {"general": "Windows", "decoration": "Decoration", "input": "Input", "misc": "Other",
            "cursor": "Pointer", "binds": "Shortcuts' behaviour", "xwayland": "Old X11 apps",
            "render": "Drawing", "dwindle": "Tiling", "master": "Master layout", "scrolling": "Row layout",
            "group": "Window groups", "gestures": "Gestures", "animations": "Animations", "debug": "Debugging",
            "ecosystem": "Hyprland itself", "opengl": "OpenGL", "layout": "Layout", "quirks": "Workarounds"}


def everything(options: dict[str, dict]) -> list[tuple[str, list[Row]]]:
    """A row for every option Hyprland has, from its own description."""
    groups: dict[str, list[Row]] = {}
    for name, d in options.items():
        first, _, rest = name.replace(".", ":").partition(":")
        title = rest.replace(":", " › ").replace("_", " ").capitalize()
        hint, value = (d.get("description") or "").strip(), d.get("current", d.get("default"))
        if isinstance(d.get("map"), dict) and d["map"]:
            pairs = [(v, str(k)) for k, v in d["map"].items()] if all(
                isinstance(v, int) for v in d["map"].values()) else [(k, str(v)) for k, v in d["map"].items()]
            row = Row("list", title, hint, opt=name, options=pairs)
        elif isinstance(value, bool):
            row = Row("switch", title, hint, opt=name)
        elif isinstance(value, (int, float)) and d.get("max") is not None and d["max"] - (d.get("min") or 0) <= 5000:
            whole = isinstance(d.get("default"), int)
            row = Row("slider", title, hint, opt=name, lo=d.get("min") or 0, hi=d["max"], step=1 if whole else 0.01)
        else:
            row = Row("text", title, hint, opt=name)
        row.words = name
        groups.setdefault(SECTIONS.get(first, first.capitalize()), []).append(row)
    return list(groups.items())
