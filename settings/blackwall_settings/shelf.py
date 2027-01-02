"""What the app menu and the wallpaper picker remember: order, groups, hidden ones.

One file, menus.json, with a part for each of the two. Hidden apps are the ones
the reader hid, plus the helpers below that packages bring and nobody opens.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

STATE = Path(os.environ.get("BW_SETTINGS_DIR") or Path.home() / ".local/state/blackwall")
FILE = STATE / "menus.json"
# Only what is certain; anything else stays until the reader hides it.
HELPERS = re.compile(r"""(avahi-discover|bssh|bvnc|x11vnc|jconsole.*|jshell.*|java-.*|policytool.*|qv4l2|qvidcap|lstopo|xgps|xgpsspeed
    |rofi|rofi-theme-selector|scrcpy-console|thunar-bulk-rename|thunar-settings|assistant|designer|linguist|qdbusviewer|fluid.*|xdvi
    |gtk[34]-.*|org\.gtk\..*|uxterm|xterm|cups|cmake-gui|electron\d*|nvim|org\.neovim\.nvim|vim|libreoffice-startcenter)$""", re.X | re.I)
DAY = 86400
KINDS = [("Internet", "Network WebBrowser Email Chat InstantMessaging"), ("Work", "Office Calendar ContactManagement"),
         ("Development", "Development IDE TextEditor"), ("Pictures, sound and video", "Graphics AudioVideo Audio Video Photography"),
         ("Games", "Game"), ("Learning", "Education Science"), ("Settings", "Settings Security"), ("Tools", "Utility System")]
SORTS = {
    "apps": [("used", "Most used"), ("last", "Last opened"), ("name", "Name"), ("added", "Newly installed"), ("kind", "Kind")],
    "wall": [("name", "Name"), ("last", "Last used"), ("added", "Newly added"), ("colour", "Colour")],
}
HUES = ["Red", "Orange", "Yellow", "Green", "Blue", "Purple", "Pink", "Grey"]


def kind_of(categories: str) -> str:
    there = set((categories or "").split(";"))
    return next((name for name, words in KINDS if there & set(words.split())), "Other")


def hue_of(pixels: bytes, step: int) -> str:
    """The colour a picture is remembered by: strong pixels count more than grey ones."""
    import colorsys
    votes = dict.fromkeys(HUES, 0.0)
    many = 0
    for i in range(0, len(pixels) - 2, step):
        h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in pixels[i:i + 3]))
        many += 1
        if s * v > 0.12:
            edges = ((15, "Red"), (42, "Orange"), (70, "Yellow"), (165, "Green"), (255, "Blue"), (290, "Purple"), (340, "Pink"), (361, "Red"))
            votes[next(name for edge, name in edges if h * 360 < edge)] += s * v
    best = max(votes, key=votes.get)
    return best if many and votes[best] / many > 0.03 else "Grey"


class Shelf:
    def __init__(self, what: str):
        self.what = what
        kept = self.read().get(what, {})
        self.all_hidden = bool(kept.get("shown"))       # the hidden ones are shown as well
        self.sort = kept.get("sort") if kept.get("sort") in dict(SORTS[what]) else SORTS[what][0][0]
        self.back = bool(kept.get("back"))
        self.group = bool(kept.get("group"))
        self.hidden = dict(kept.get("hidden", {}))      # key: True hidden, False shown although a helper
        self.last = dict(kept.get("last", {}))
        self.folders = [dict(f) for f in kept.get("folders", [])]      # each: id, name, apps (keys), from (the suite it was)
        self.apart = list(kept.get("apart", []))        # suites the reader does not want as a folder

    @staticmethod
    def read() -> dict:
        try:
            data = json.loads(FILE.read_text())
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    @classmethod
    def keep(cls, what: str, **values) -> None:
        """One part of the file, for whoever has a choice to remember."""
        data = cls.read()
        data[what] = data.get(what, {}) | values
        STATE.mkdir(parents=True, exist_ok=True)
        half = FILE.with_suffix(f".{os.getpid()}")
        half.write_text(json.dumps(data, indent=1, ensure_ascii=False))
        half.replace(FILE)

    def write(self) -> None:
        self.keep(self.what, **{"sort": self.sort, "back": self.back, "group": self.group, "shown": self.all_hidden, "hidden": self.hidden, "last": self.last,
                                   **({"folders": self.folders, "apart": self.apart} if self.what == "apps" else {})})

    def is_hidden(self, key: str) -> bool:
        if key in self.hidden:
            return self.hidden[key]
        return self.what == "apps" and bool(HELPERS.match(key.removesuffix(".desktop")))

    def hide(self, key: str, away: bool) -> None:
        self.hidden[key] = away
        self.write()

    # ---- folders ------------------------------------------------------------
    def folder(self, which: str) -> dict | None:
        return next((f for f in self.folders if f["id"] == which), None)

    def folder_of(self, key: str) -> dict | None:
        return next((f for f in self.folders if key in f["apps"]), None)

    def new_folder(self, name: str, apps: list[str] = (), suite: str = "") -> str:
        """An app is in one folder at most, so it leaves the one it was in."""
        for f in self.folders:
            f["apps"] = [a for a in f["apps"] if a not in apps]
        made = {"id": f"folder:{time.time_ns()}", "name": name.strip() or "Folder", "apps": list(apps)}
        if suite:
            made["from"] = suite
        self.folders.append(made)
        self.write()
        return made["id"]

    def put(self, key: str, which: str = "") -> None:
        """Into that folder, or without one back among all programs."""
        for f in self.folders:
            if key in f["apps"]:
                f["apps"].remove(key)
            if f["id"] == which:
                f["apps"].append(key)
        self.write()

    def rename(self, which: str, name: str) -> None:
        if name.strip() and (f := self.folder(which)):
            f["name"] = name.strip()
            self.write()

    def dissolve(self, which: str) -> None:
        """The folder goes, its apps come back among the others."""
        if which.startswith("suite:"):
            self.apart.append(which.removeprefix("suite:"))
        elif f := self.folder(which):
            self.folders.remove(f)
            if f.get("from"):
                self.apart.append(f["from"])
        self.write()

    def opened(self, key: str) -> None:
        self.last[key] = int(time.time())
        self.write()

    def choose(self, sort: str) -> None:
        """The same order a second time turns it around."""
        self.back = not self.back if sort == self.sort else False
        self.sort = sort
        self.write()

    # ---- order ------------------------------------------------------------
    @staticmethod
    def weight(item) -> float:
        """Folders stand at the head of "Now and then", however much is used in them."""
        return 3.9 if getattr(item, "folder", False) else item.weight

    def place(self, item) -> tuple:
        by = {"used": -self.weight(item), "last": -self.last.get(item.key, 0), "added": -item.added,
              "kind": next((n for n, (k, _) in enumerate(KINDS) if k == item.kind), 99),
              "colour": HUES.index(item.kind) if item.kind in HUES else 99}
        return by.get(self.sort, 0), item.name.lower()

    def ordered(self, items: list) -> list:
        out = sorted(items, key=self.place, reverse=self.back)
        return out

    def title(self, item) -> str:
        """The group an item belongs to follows from the order."""
        if self.sort == "used":
            weight = self.weight(item)
            return "Every day" if weight >= 15 else "Often" if weight >= 4 else "Now and then" if weight else "Not opened yet"
        if self.sort in ("last", "added"):
            then = self.last.get(item.key, 0) if self.sort == "last" else item.added
            gone = time.time() - then
            if not then:
                return "Not opened yet" if self.what == "apps" else "Not used yet"
            return next((name for days, name in ((1, "Today"), (7, "This week"), (31, "This month"), (366, "This year")) if gone < days * DAY), "Earlier")
        if self.sort == "name":
            first = item.name[:1].upper()
            return first if first.isalpha() else "0 to 9"
        return item.kind or "Other"

    def sections(self, items: list) -> list[tuple[str, list]]:
        """What to show, in order: groups with a title, or one without; hidden ones always last and apart."""
        seen = self.ordered([i for i in items if not self.is_hidden(i.key)])
        away = self.ordered([i for i in items if self.is_hidden(i.key)]) if self.all_hidden else []
        if self.group:
            groups: dict[str, list] = {}
            for item in seen:
                groups.setdefault(self.title(item), []).append(item)
            out = list(groups.items())
        else:
            out = [("", seen)] if seen else []
        return out + ([("Hidden", away)] if away else [])
