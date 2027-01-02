"""The menus of the rice: apps, files, windows, and any list a script asks about.

One process stays in the background, so a menu is on the screen at once. A script
talks to it through scripts/blackwall-launch, which takes the few rofi options
used here, and falls back to rofi when this does not answer.
"""
from __future__ import annotations

import gc
import hashlib
import json
import os
import re
import select
import shutil
import socket
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from ctypes import CDLL
from pathlib import Path

os.environ.setdefault("GSK_RENDERER", "gl")     # Vulkan would wake a sleeping NVIDIA card
CDLL("libgtk4-layer-shell.so.0")                # has to be loaded before GTK

import cairo  # noqa: E402
import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, Pango  # noqa: E402
from gi.repository import Gtk4LayerShell as Layer  # noqa: E402

from blackwall_theme.live import follow  # noqa: E402

from .kit import EASE, glide, glyph, menu_css, on_click, pick  # noqa: E402
from .screen import active  # noqa: E402
from .shelf import Shelf, SORTS, hue_of, kind_of  # noqa: E402
from . import spot  # noqa: E402
from .spot import Spot  # noqa: E402

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.append(str(SCRIPTS))
from blackwall_glyphs import OWN as PICTURES, picture_for  # noqa: E402

RUN = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "blackwall"
SOCKET = RUN / "launcher.sock"
STATE = Path(os.environ.get("BW_SETTINGS_DIR") or Path.home() / ".local/state/blackwall")
COUNTS = STATE / "launched.json"
THUMBS = Path.home() / ".cache/blackwall/thumbs"
OWN = {"blackwall-settings.desktop": 40, "blackwall-system.desktop": 30, "blackwall-reminders.desktop": 25}
TABS = [("apps", "󰀻", "Apps"), ("files", "󰉋", "Files"), ("ssh", "󰒋", "SSH"), ("windows", "󰖯", "Windows")]
LAYOUTS = {     # columns, icon size, width, height
    "grid": (7, 76, 0, 0), "list": (1, 30, 700, 560), "compact": (1, 24, 560, 440),
    "wall": (3, 0, 1240, 820), "shots": (3, 0, 1240, 780), "power": (6, 64, 0, 0),
}


def css(t) -> str:
    return f"""
* {{ outline: none; }}
window.menu {{ background: transparent; color: {t.fg.css}; font-family: {t.font_ui}; font-size: {t.size(14)}; }}
@keyframes come {{ from {{ opacity: 0; transform: scale(0.965); }} to {{ opacity: 1; transform: none; }} }}
@keyframes rise {{ from {{ opacity: 0; transform: translateY(22px) scale(0.94); }} to {{ opacity: 1; transform: none; }} }}
/* GTK tells the compositor which parts to blur, and without a filter that is none. */
.scrim, .sheet {{ backdrop-filter: blur(24px); }}
.scrim {{ background: linear-gradient(180deg, {t.bg.alpha(52).css}, {t.bg.alpha(68).css}); }}
.sheet {{ background: linear-gradient(158deg, {t.glass_hi.css}, {t.glass.css} 45%, {t.glass_lo.css}); border-radius: 26px; padding: 14px;
          box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 1px 0 {t.rim_top.css}; animation: come 190ms {EASE}; }}
.find {{ min-height: 34px; padding: 6px 18px; font-size: {t.size(17)}; color: {t.fg.css}; }}
.field {{ background: {t.sunken.css}; border-radius: 999px; padding: 2px 8px 2px 18px; box-shadow: inset 0 0 0 1px {t.edge.css};
          transition: box-shadow 200ms {EASE}; }}
.scrim .field {{ background: {t.raised_hi.css}; box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 1px 0 {t.rim_top.css}; }}
.field:focus-within {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.in-list .field {{ box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.in-list .find {{ caret-color: transparent; color: {t.muted.css}; }}
.in-list .sel {{ box-shadow: inset 0 0 0 2px {t.accent.css}; }}
.find > placeholder {{ color: {t.faint.css}; }}
.find selection {{ background: {t.accent.css}; color: {t.on_accent.css}; }}
.glyph {{ font-family: {t.font_icon}; font-size: {t.size(17)}; color: {t.muted.css}; }}
.what {{ color: {t.accent.css}; font-weight: 600; font-size: {t.size(14)}; }}
.path {{ padding: 2px 4px; }}
.step {{ background: transparent; border: none; box-shadow: none; padding: 3px 9px; min-height: 0; border-radius: 999px; font-size: {t.size(13)};
         font-weight: 500; color: {t.muted.css}; transition: background 160ms, color 160ms; }}
.step:hover {{ background: {t.hover.css}; color: {t.fg.css}; }}
.step:last-child {{ color: {t.fg.css}; }}
.slash {{ color: {t.faint.css}; font-size: {t.size(12)}; }}
listview {{ background: transparent; padding: 4px; }}
listview > row, listview > row:hover, listview > row:selected {{ background: transparent; border: none; box-shadow: none; padding: 0; outline: none; }}
.line {{ border-radius: 14px; padding: 8px 14px; margin: 1px 4px; transition: background 140ms {EASE}; }}
.line:hover {{ background: {t.hover.css}; }}
.line.sel {{ background: {t.accent_lo.css}; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.head {{ font-size: {t.size(13)}; font-weight: 600; color: {t.muted.css}; margin: 18px 14px 6px 14px; }}
.head.first {{ margin-top: 4px; }}
.away {{ opacity: 0.55; }}
.tool {{ background: transparent; border: none; box-shadow: none; border-radius: 999px; padding: 0; min-width: 32px; min-height: 32px;
         color: {t.muted.css}; transition: background 160ms, color 160ms; }}
.tool .glyph {{ font-size: {t.size(16)}; color: inherit; }}
.tool:hover {{ background: {t.hover.css}; color: {t.fg.css}; }}
.tool.on {{ background: {t.accent.css}; color: {t.on_accent.css}; }}
{menu_css(t)}
{spot.css(t)}
.count {{ background: {t.bad.css}; color: #fff; border-radius: 999px; font-size: {t.size(12)}; font-weight: 700; min-width: 20px; padding: 1px 3px; }}
.square {{ border-radius: 28px; background: {t.raised_hi.css}; box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 1px 0 {t.rim_top.css}; margin: 8px; }}
.square:hover {{ background: {t.hover.css}; }}
.square.sel {{ background: {t.accent_lo.css}; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.square .name {{ font-size: {t.size(15)}; font-weight: 600; }}
.tile {{ border-radius: 24px; padding: 20px 8px 14px 8px; margin: 5px; transition: background 180ms {EASE}; }}
.tile .art {{ transition: transform 260ms {EASE}; -gtk-icon-shadow: 0 6px 14px rgba(0,0,0,0.35); }}
.tile:hover {{ background: {t.hover.css}; }}
.tile:hover image.art, .tile.sel image.art {{ transform: scale(1.09); }}
.tile.sel {{ background: {t.accent_lo.css}; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.fresh {{ animation: rise 340ms {EASE} both; }}
{"".join(f".late{n} {{ animation-delay: {n * 22}ms; }}" for n in range(14))}
.name {{ font-weight: 500; color: {t.fg.css}; }}
.tile .name {{ font-size: {t.size(14)}; }}
/* A folder: a glass plate with its programs on it, and a folder sign before the name. */
.plate {{ border-radius: 20px; padding: 8px; background: linear-gradient(158deg, {t.raised_hi.css}, {t.raised_lo.css});
          box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 1px 0 {t.rim_top.css}; transition: transform 260ms {EASE}, box-shadow 180ms {EASE}; }}
.line .plate {{ border-radius: 9px; padding: 3px; }}
.plate.bare {{ background: transparent; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.plate .glyph {{ color: {t.faint.css}; }}
.tile:hover .plate, .tile.sel .plate {{ transform: scale(1.07); }}
.mark {{ font-family: {t.font_icon}; font-size: {t.size(13)}; color: {t.accent.css}; }}
.into {{ background: {t.accent_lo.css}; box-shadow: inset 0 0 0 2px {t.accent.css}; }}
.into .plate, .tile.into image.art {{ transform: scale(1.14); }}
.step.into {{ color: {t.fg.css}; }}
.named {{ background: {t.sunken.css}; color: {t.fg.css}; border: none; border-radius: 12px; padding: 6px 12px; min-height: 26px; margin: 6px 4px 0 4px;
          box-shadow: inset 0 0 0 1px {t.accent_edge.css}; caret-color: {t.accent.css}; outline: none; }}
.sub {{ font-size: {t.size(12)}; color: {t.muted.css}; }}
.shot {{ border-radius: 16px; background: {t.sunken.css}; }}
.tabs {{ background: {t.sunken.css}; border-radius: 999px; padding: 4px; }}
.tab {{ background: transparent; border: none; box-shadow: none; border-radius: 999px; padding: 7px 16px; min-height: 0; color: {t.muted.css};
        font-weight: 600; font-size: {t.size(13)}; transition: background 200ms {EASE}, color 200ms; }}
.tab .glyph {{ font-size: {t.size(15)}; color: inherit; }}
.tab:hover {{ color: {t.fg.css}; }}
.tab.on {{ background: {t.accent.css}; color: {t.on_accent.css}; }}
.empty {{ color: {t.muted.css}; padding: 40px; }}
.empty .glyph {{ font-size: {t.size(38)}; color: {t.faint.css}; }}
scrollbar {{ background: transparent; border: none; }}
scrollbar slider {{ background: {t.edge.css}; border: none; border-radius: 999px; min-width: 5px; }}
"""


class Item(GObject.Object):
    def __init__(self, name: str, sub: str = "", icon=None, act=None, raw: str = "", words: str = "", weight: float = 0,
                 key: str = "", added: float = 0, kind: str = "", app=None):
        super().__init__()
        self.inside: list[Item] = []        # the programs of a folder
        self.folder = False                 # also an empty one is a folder
        self.name, self.sub, self.icon, self.act, self.raw = name, sub, icon, act, raw or name
        self.words = f"{name} {sub} {words}".lower()
        self.weight, self.key, self.added, self.kind, self.app = weight, key, added, kind, app


def fits(item: Item, asked: list[str]) -> bool:
    return all(word in item.words for word in asked)


def closeness(item: Item, text: str) -> tuple:
    """Smaller is better: the name starts with it, a word in it does, or it is somewhere."""
    name = item.name.lower()
    place = 0 if name.startswith(text) else 1 if re.search(rf"\b{re.escape(text)}", name) else 2 if text in name else 3
    return place, -item.weight, name


# ---- what the menus show ---------------------------------------------------
def counts() -> dict:
    try:
        return json.loads(COUNTS.read_text())
    except (OSError, ValueError):
        found = {}      # the first time: what rofi counted
        try:
            for line in (Path.home() / ".cache/rofi3.druncache").read_text().splitlines():
                times, _, name = line.partition(" ")
                found[name] = int(times)
        except (OSError, ValueError):
            pass
        return found


def launch(command: str, terminal: bool = False) -> None:
    """Through Hyprland, so nothing hangs on to this process or its settings."""
    if terminal:
        command = f"kitty -e {command}"
    subprocess.Popen(["hyprctl", "dispatch", f"hl.dsp.exec_cmd({json.dumps(command)})"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def open_app(app: Gio.DesktopAppInfo) -> None:
    seen = counts()
    seen[app.get_id()] = seen.get(app.get_id(), 0) + 1
    STATE.mkdir(parents=True, exist_ok=True)
    COUNTS.write_text(json.dumps(seen))
    Shelf("apps").opened(app.get_id())
    launch(f"gtk-launch {GLib.shell_quote(app.get_id())}")


INSTALLED: list = []            # reading 300 .desktop files takes longer than drawing the menu


def installed() -> list:
    if not INSTALLED:
        for app in Gio.AppInfo.get_all():
            if app.should_show():
                own = picture_for(app.get_id())
                try:
                    since = os.stat(app.get_filename()).st_ctime
                except (OSError, TypeError):
                    since = 0
                INSTALLED.append((app, app.get_id(), app.get_display_name(), app.get_description() or "", own or app.get_icon(),
                                  " ".join(app.get_keywords() or []), since, kind_of(app.get_categories())))
    return INSTALLED


def apps() -> list[Item]:
    seen = counts()
    return [Item(name, about, icon, lambda a=app: open_app(a), words=words, weight=max(seen.get(key, 0), OWN.get(key, 0)),
                 key=key, added=since, kind=kind, app=app) for app, key, name, about, icon, words, since, kind in installed()]


#: Suites that take one tile together: how their desktop files start, the name, the picture.
SUITES = [("libreoffice-", "LibreOffice", "libreoffice-startcenter")]


def folded(items: list[Item], shelf: Shelf) -> list[Item]:
    """What belongs together as one tile: the reader's folders, then the suites that are left."""
    def tile(key: str, name: str, inside: list[Item]) -> Item:
        many = len(inside)
        made = Item(name, f"{many} {'program' if many == 1 else 'programs'}" if many else "Empty", key=key, words="folder",
                    weight=max((i.weight for i in inside), default=0), added=max((i.added for i in inside), default=0),
                    kind=inside[0].kind if inside else "")
        shelf.last[key] = max((shelf.last.get(i.key, 0) for i in inside), default=0)
        made.inside, made.folder = inside, True
        return made
    there, out = {i.key: i for i in items}, []
    for folder in shelf.folders:
        inside = [there[key] for key in folder["apps"] if key in there and (shelf.all_hidden or not shelf.is_hidden(key))]
        out.append(tile(folder["id"], folder["name"], inside))
        items = [i for i in items if i.key not in folder["apps"]]
    mine = {f.get("from") for f in shelf.folders} | set(shelf.apart)
    for start, name, _icon in SUITES:
        # Hidden ones stay where they are, and one alone needs no tile.
        inside = [i for i in items if i.key.startswith(start) and not shelf.is_hidden(i.key)]
        if start not in mine and len(inside) > 1:
            out.append(tile(f"suite:{start}", name, inside))
            items = [i for i in items if i not in inside]
    return items + out


def clients() -> list[dict]:
    try:
        said = json.loads(subprocess.run(["hyprctl", "clients", "-j"], capture_output=True, text=True, timeout=2).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    return [w for w in said if w.get("mapped") and w.get("class")]


def windows_of(app) -> list[str]:
    """The addresses of an app's open windows."""
    stem = app.get_id().removesuffix(".desktop")
    names = {stem, app.get_startup_wm_class() or stem, stem.rsplit(".", 1)[-1] if stem.count(".") > 1 else stem}
    names = {n.lower() for n in names}
    return [w["address"] for w in clients() if names & {w["class"].lower(), (w.get("initialClass") or "").lower()}]


def close_windows(which: list[str]) -> None:
    for address in which:
        subprocess.Popen(["hyprctl", "dispatch", f'hl.dsp.window.close({{ window = "address:{address}" }})'], stdout=subprocess.DEVNULL)


def can(what: str) -> bool:
    """Whether this machine can sleep to disk."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        said = bus.call_sync("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager", what, None, None, 0, 500)
        return said.unpack()[0] in ("yes", "challenge")
    except GLib.Error:
        return False


def power() -> list[Item]:
    choices = [("Lock", "lock", f"{SCRIPTS}/blackwall-lock", "l"), ("Sleep", "sleep", "systemctl suspend", "s"),
               ("Hibernate", "hibernate", "systemctl hibernate", "h"), ("Log out", "logout", "hyprctl dispatch 'hl.dsp.exit()'", "e"),
               ("Restart", "restart", "systemctl reboot", "r"), ("Shut down", "off", "systemctl poweroff", "p")]
    return [Item(name, icon=str(PICTURES / f"blackwall-{icon}.svg"), act=lambda c=command: launch(c), key=key)
            for name, icon, command, key in choices if key != "h" or can("CanHibernate")]


def open_path(path: Path) -> None:
    launch(f"xdg-open {GLib.shell_quote(str(path))}")


def size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return ""


def ago(then: float) -> str:
    gone = time.time() - then
    for unit, name in ((86400, "d"), (3600, "h"), (60, "min")):
        if gone >= unit:
            return f"{gone / unit:.0f} {name} ago" if gone < 86400 * 60 else time.strftime("%d %b %Y", time.localtime(then))
    return "now"


def picture_of(path: Path):
    kind = Gio.content_type_guess(path.name, None)[0]
    return Gio.content_type_get_icon(kind)


def up(folder: Path, menu) -> list[Item]:
    """The first row in every folder: one level up."""
    if folder == folder.parent:
        return []
    return [Item("..", str(folder.parent).replace(str(Path.home()), "~", 1), Gio.ThemedIcon.new("go-up"), lambda: menu.enter(folder.parent), key="..")]


def files(folder: Path, menu) -> list[Item]:
    try:
        found = sorted(os.scandir(folder), key=lambda e: (not os.path.isdir(e.path), e.name.startswith("."), e.name.lower()))
    except OSError:
        found = []
    out = up(folder, menu)
    for entry in found:
        path = Path(entry.path)
        try:
            about = entry.stat()
        except OSError:
            continue
        if path.is_dir():
            out.append(Item(entry.name, ago(about.st_mtime), Gio.ThemedIcon.new("folder"), lambda p=path: menu.enter(p)))
        else:
            out.append(Item(entry.name, f"{size(about.st_size)}  ·  {ago(about.st_mtime)}", picture_of(path), lambda p=path: open_path(p)))
    return out


# ---- every file --------------------------------------------------------------
INDEX = RUN / "files.idx"
#: folders full of files nobody looks for by name: caches, packages, builds
SKIP = ("node_modules", ".git", ".cache", "Cache", "Code Cache", "Trash", "__pycache__", ".venv", "venv", "site-packages", ".npm", ".rustup",
        ".gradle", ".bun", ".snapshots", "go/pkg", ".cargo/registry", "Unity/Hub", "Android/Sdk", ".arduino15", ".platformio", ".var/app",
        ".codex/.tmp", ".local/share/nvm", ".local/share/pnpm", "target/debug", "target/release", "dist-packages", ".next", ".turbo", ".steam",
        "drive_c", "objects/pack")
INDEXING = threading.Lock()


def index_files() -> None:
    """The names of all files, for searching everywhere. Made again when older than
    three minutes, at the lowest priority, while the old list still answers."""
    if changed_at(str(INDEX)) > time.time() - 180 or not INDEXING.acquire(blocking=False):
        return
    try:
        RUN.mkdir(parents=True, exist_ok=True)
        fresh = INDEX.with_suffix(".new")
        skip = [part for name in SKIP for part in ("--exclude", name)]
        with open(fresh, "w") as f:
            subprocess.run(["nice", "-n", "19", "fd", "--hidden", "--no-ignore", "--threads", "4", *skip, ".", str(Path.home()), "/etc", "/opt"],
                           stdout=f, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=60)
        if fresh.stat().st_size:
            fresh.replace(INDEX)
    except (OSError, subprocess.TimeoutExpired):
        pass
    finally:
        INDEXING.release()


def found_files(lines: list[str], base: Path, menu) -> list[Item]:
    out, home = [], str(Path.home())
    for line in lines:
        path = Path(line)
        place = str(path.parent.relative_to(base)) if base != Path("/") else str(path.parent).replace(home, "~", 1)
        if line.endswith("/") or path.is_dir():
            out.append(Item(path.name, place, Gio.ThemedIcon.new("folder"), lambda p=path: menu.enter(p)))
        elif path.exists():
            out.append(Item(path.name, place, picture_of(path), lambda p=path: open_path(p)))
    return out


def everywhere(text: str, menu) -> list[Item]:
    """fzf over every file: parts of names and folders in any order, best first."""
    index_files_soon()
    for _ in range(100):                # the very first time the list is still being made
        if INDEX.exists() or menu.answered:
            break
        time.sleep(0.1)
    try:
        with open(INDEX) as names:
            ask = subprocess.Popen(["fzf", "--scheme=path", "--filter", text.replace("~", str(Path.home()))], stdin=names,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                   env={k: v for k, v in os.environ.items() if not k.startswith("FZF_")})
            lines = [line.rstrip("\n") for _, line in zip(range(80), ask.stdout)]
            ask.stdout.close()
            ask.kill()
            ask.wait()
    except OSError:
        return []
    # Among equals, one's own files before the system's and before what programs keep.
    home = str(Path.home())
    far = (f"{home}/.local/state/", f"{home}/.local/share/")
    order = sorted(range(len(lines)), key=lambda n: n + (10 if not lines[n].startswith(home) or lines[n].startswith(far) else 0))
    return found_files([lines[n] for n in order], Path("/"), menu)


def index_files_soon() -> None:
    threading.Thread(target=index_files, daemon=True).start()


def servers(menu) -> list[Item]:
    """The servers of ~/.ssh/config. One that is only an address has no name to choose it by."""
    try:
        found = json.loads(subprocess.run([str(SCRIPTS / "blackwall-ssh"), "list"], capture_output=True, text=True, timeout=5).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    out = []
    for one in found:
        if one["alias"] == one["host"] and not one["title"]:
            continue
        where = (one["user"] + "@" if one["user"] else "") + one["host"] + (":" + one["port"] if one["port"] else "")
        out.append(Item(one["title"] or one["alias"], "  ·  ".join(([one["alias"]] if one["title"] else []) + [where]),
                        str(PICTURES / "blackwall-server.svg"), lambda a=one["alias"]: ssh_do("connect", a), key=one["alias"]))
    return sorted(out, key=lambda i: i.name.lower())


def ssh_do(*what: str) -> None:
    subprocess.Popen([str(SCRIPTS / "blackwall-ssh"), *what], start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def windows() -> list[Item]:
    icons = {}
    for app, key, _name, _about, icon, *_ in installed():
        for name in (app.get_startup_wm_class(), key.removesuffix(".desktop")):
            if name:
                icons.setdefault(name.lower(), icon)
    out = []
    for w in sorted(clients(), key=lambda w: w.get("focusHistoryID", 99)):
        if w.get("class"):
            go = f'hl.dsp.focus({{ window = "address:{w["address"]}" }})'
            out.append(Item(w["title"] or w["class"], f"{w['class']}  ·  {w['workspace']['name']}",
                            icons.get(w["class"].lower()) or Gio.ThemedIcon.new(w["class"].lower()),
                            lambda g=go: subprocess.Popen(["hyprctl", "dispatch", g], stdout=subprocess.DEVNULL)))
    return out


def changed_at(path: str) -> float:
    try:
        return os.stat(path).st_mtime
    except OSError:
        return 0


def lines(text: str, pictures: bool = False) -> list[Item]:
    """dmenu lines, with rofi's way of naming an icon."""
    out = []
    for line in text.split("\n"):
        if not line:
            continue
        name, _, more = line.partition("\0")
        icon = more.split("\x1f")[1] if more.startswith("icon\x1f") else None
        shown = re.sub(r"^\d+\t", "", name)         # cliphist's number is for the script, not for the reader
        out.append(Item(shown.replace("\t", "  "), icon=icon, raw=name, key=icon or name,
                        added=changed_at(icon) if pictures and icon else 0, kind=COLOURS.get(icon or "", "")))
    return out


# ---- pictures --------------------------------------------------------------
WORK = ThreadPoolExecutor(max_workers=4)
COLOURS: dict[str, str] = {}    # what colour a wallpaper is, found once


def thumbnail(path: str, then) -> None:
    """A small copy, made once and kept. `then` gets the texture on the main loop."""
    def work():
        try:
            about = os.stat(path)
            kept = THUMBS / (hashlib.sha1(f"{path}{about.st_mtime_ns}{about.st_size}".encode()).hexdigest() + ".jpg")
            if not kept.exists():
                THUMBS.mkdir(parents=True, exist_ok=True)
                half = kept.with_suffix(f".{threading.get_ident()}")
                GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 640, 400, True).savev(str(half), "jpeg", ["quality"], ["88"])
                half.replace(kept)
            if path not in COLOURS:
                small = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(kept), 24, 15, False)
                COLOURS[path] = hue_of(small.get_pixels(), small.get_n_channels())
            texture = Gdk.Texture.new_from_filename(str(kept))
        except (OSError, GLib.Error):
            return
        GLib.idle_add(lambda: then(texture) and False)
    WORK.submit(work)


# ---- the window ------------------------------------------------------------
class Row(GObject.Object):
    """One line of the list: as many items as there are columns, or the title of a group."""
    def __init__(self, items: list[Item], first: int = 0, title: str = "", top: bool = False):
        super().__init__()
        self.items, self.first, self.title, self.top = items, first, title, top


class Menu(Gtk.Window):
    def __init__(self, app, asked: dict, reply):
        super().__init__(application=app, css_classes=["menu"], decorated=False)
        self.reply, self.asked = reply, asked
        self.answered = False
        self.dmenu = asked.get("dmenu", False)
        self.layout = asked.get("layout") if asked.get("layout") in LAYOUTS else "list"
        self.tab = {"drun": "apps", "filebrowser": "files", "window": "windows", "ssh": "ssh"}.get(asked.get("show", ""), "apps")
        self.suite = ""                     # the key of the folder that is open
        self.naming = False                 # a name is being typed in a small window
        self.pull = 0                       # scrolling while something is dragged to the edge
        self.folder = Path(os.path.expanduser(asked.get("folder") or "~"))
        self.columns, self.art, width, height = LAYOUTS[self.layout]
        self.born = time.monotonic()
        self.cells = set()                  # the lines GTK has on the screen
        self.round = 0
        self.items: list[Item] = []
        self.flat: list[Item] = []          # what is shown, in order
        self.spot: list[tuple[int, int]] = []   # row and column of each of them
        self.at = 0
        self.tiles: dict[int, Gtk.Widget] = {}
        self.later = 0
        self.more: list[Row] = []           # rows not given to GTK yet
        self.pop: Gtk.Popover | None = None
        self.near = bool(Shelf.read().get("files", {}).get("near"))       # files: search only the folder in view
        self.in_list = False                # the arrows belong to the list, not to the text
        self.shelf = Shelf("wall") if self.layout == "wall" else None if self.dmenu or self.layout == "power" else Shelf("apps")

        Layer.init_for_window(self)
        screen = active()
        Layer.set_monitor(self, screen)
        unseen = asked.get("unseen", False)
        Layer.set_namespace(self, "bw_warm" if unseen else "bw_launcher")
        Layer.set_layer(self, Layer.Layer.OVERLAY)
        Layer.set_exclusive_zone(self, -1)
        Layer.set_keyboard_mode(self, Layer.KeyboardMode.NONE if unseen else Layer.KeyboardMode.EXCLUSIVE)
        if unseen:
            self.set_opacity(0.01)          # at 0 GTK draws nothing
            self.connect("map", lambda *_: self.get_surface().set_input_region(cairo.Region()))
        for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(self, edge, True)

        place = screen.get_geometry()
        self.find = Gtk.Text(css_classes=["find"], hexpand=True,
                             placeholder_text=asked.get("placeholder") or ("Search" if not self.dmenu or asked.get("text") else ""))
        self.find.set_text(asked.get("filter", ""))
        self.find.connect("changed", lambda *_: self.narrow())
        field = Gtk.Box(css_classes=["field"], spacing=4)
        field.append(Gtk.Label(label="󰍉" if not self.dmenu or asked.get("text") else "󰏫", css_classes=["glyph"]))
        if self.dmenu and asked.get("prompt"):
            field.append(Gtk.Label(label=asked["prompt"], css_classes=["what"], margin_start=8, ellipsize=Pango.EllipsizeMode.END, max_width_chars=32))
        field.append(self.find)
        self.tools = Gtk.Box(spacing=2, valign=Gtk.Align.CENTER)
        field.append(self.tools)

        self.store = Gio.ListStore(item_type=Row)
        maker = Gtk.SignalListItemFactory()
        maker.connect("setup", self.setup)
        maker.connect("bind", self.bind)
        maker.connect("unbind", self.unbind)
        if self.layout == "grid":
            self.columns = max(3, min(9, int(place.width * 0.8 // 205)))
        self.list = Gtk.ListView(model=Gtk.NoSelection(model=self.store), factory=maker, can_focus=False)
        self.scroller = Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        if not self.dmenu and self.layout != "power":
            edge = Gtk.DropControllerMotion()
            edge.connect("motion", lambda _c, _x, y: self.drag_scroll(y))
            edge.connect("leave", lambda _c: self.drag_scroll(None))
            self.scroller.add_controller(edge)
        glide(self.scroller, 150 if self.columns > 1 else 110)
        nothing = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, css_classes=["empty"], valign=Gtk.Align.CENTER)
        nothing.append(Gtk.Label(label="󰱼", css_classes=["glyph"]))
        self.nothing = Gtk.Label(label="Nothing found")
        nothing.append(self.nothing)
        self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=120, vexpand=True)
        self.pages.add_named(self.scroller, "list")
        self.pages.add_named(nothing, "none")
        self.path = Gtk.Box(css_classes=["path"], visible=False)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        if self.layout == "power":
            sheet = Gtk.CenterBox(css_classes=["scrim"])
            body = self.squares()
            sheet.set_center_widget(body)
        elif self.layout == "grid":
            field.set_halign(Gtk.Align.CENTER)
            field.set_size_request(460, -1)
            body.append(field)
            self.path.set_halign(Gtk.Align.CENTER)
            body.append(self.path)
            body.append(self.pages)
            body.set_margin_top(int(place.height * 0.07))
            body.set_margin_start(int(place.width * 0.1))
            body.set_margin_end(int(place.width * 0.1))
            body.set_spacing(int(place.height * 0.035))
            sheet = Gtk.Box(css_classes=["scrim"])
            body.set_hexpand(True)
            sheet.append(body)
        else:
            body.add_css_class("sheet")
            body.append(field)
            body.append(self.path)
            typed_only = self.dmenu and not asked.get("text")
            if not typed_only:
                body.append(self.pages)
            if not self.dmenu:
                body.append(self.bar())
            body.set_halign(Gtk.Align.CENTER)
            body.set_valign(Gtk.Align.CENTER)
            body.set_size_request(min(width, place.width - 60), -1 if typed_only else min(height, place.height - 120))
            sheet = Gtk.CenterBox(orientation=Gtk.Orientation.VERTICAL)
            sheet.set_center_widget(body)
        self.body = body
        self.set_child(sheet)

        away = Gtk.GestureClick()
        away.connect("released", self.outside)
        sheet.add_controller(away)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.connect("close-request", lambda *_: self.answer(1) or False)
        if self.layout != "power":
            self.fill()
            self.find.grab_focus()
            self.find.set_position(-1)

    def squares(self) -> Gtk.Widget:
        """The power menu: a row of equal squares, each with its key."""
        row = Gtk.Box(homogeneous=True, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.flat = power()
        for n, item in enumerate(self.flat):
            inside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER, vexpand=True)
            inside.append(Gtk.Image(file=item.icon, pixel_size=self.art))
            inside.append(Gtk.Label(label=item.name, css_classes=["name"]))
            inside.append(Gtk.Label(label=item.key.upper(), css_classes=["sub"]))
            square = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["square", "fresh", f"late{n * 2}"], overflow=Gtk.Overflow.HIDDEN)
            square.set_size_request(172, 172)
            square.append(inside)
            on_click(square, lambda i=item: self.take(i))
            self.tiles[n] = square
            self.spot.append((0, n))
            row.append(square)
        self.choose(0)
        return row

    # ---- order, groups, hidden ones ---------------------------------------
    def show_tools(self) -> None:
        while child := self.tools.get_first_child():
            self.tools.remove(child)

        def tool(sign: str, tip: str, act, on: bool = False) -> Gtk.Button:
            button = Gtk.Button(child=glyph(sign), css_classes=["tool"] + (["on"] if on else []), can_focus=False, tooltip_text=tip)
            button.connect("clicked", lambda b: act(b))
            self.tools.append(button)
            return button
        if not self.dmenu and self.tab == "files":
            tool("󰉖" if self.near else "󰍉", "Searching only this folder. Click to search everywhere (Ctrl+G)" if self.near
                 else "Searching everywhere. Click to search only this folder (Ctrl+G)", lambda _b: self.scope(), self.near)
        if not self.dmenu and self.tab == "ssh":
            tool("󰐕", "Add a server (Ctrl+N)", lambda _b: self.server_form())
        if not self.shelf or (not self.dmenu and self.tab != "apps"):
            return
        shelf = self.shelf
        if not self.dmenu and not self.suite:
            tool("󰉗", "New folder (Ctrl+N)", lambda b: self.name_folder(b))
        tool("󰒺", "Order", self.orders)
        tool("󰕰", "In groups", lambda _b: self.change(group=not shelf.group), shelf.group)
        many = sum(shelf.is_hidden(i.key) for i in self.items)
        if many:
            tool("󰈈" if shelf.all_hidden else "󰈉", f"{many} hidden", lambda _b: self.change(hidden=not shelf.all_hidden), shelf.all_hidden)

    def scope(self) -> None:
        self.near = not self.near
        Shelf.keep("files", near=self.near)
        self.show_tools()
        self.narrow()

    def server_form(self, alias: str = "") -> None:
        ssh_do("form", *([alias] if alias else []))
        self.answer(1)

    def change(self, group: bool | None = None, hidden: bool | None = None) -> None:
        if group is not None:
            self.shelf.group = group
            self.shelf.write()
        if hidden is not None:
            self.shelf.all_hidden = hidden
            self.shelf.write()
        self.show_tools()
        self.narrow()

    def popup(self, over: Gtk.Widget, inside: Gtk.Widget, x: float | None = None, y: float = 0) -> Gtk.Popover:
        self.shut_popup()
        pop = self.pop = Gtk.Popover(child=inside, has_arrow=False, position=Gtk.PositionType.BOTTOM)
        # It hangs on the sheet: a button or a tile may be gone before it closes.
        pop.set_parent(self.get_child())
        ok, box = over.compute_bounds(self.get_child())
        spot = Gdk.Rectangle()
        spot.x, spot.y, spot.width, spot.height = int(box.get_x()), int(box.get_y()), int(box.get_width()), int(box.get_height())
        if x is not None:
            # Beside the pointer, not under it: a two-finger tap often ends in a second,
            # plain one, and that opened the program. Where the edge of the screen pushes
            # the menu under the pointer it is deaf until the pointer moves. Not longer:
            # on a touchpad the finger is on "Hide" and taps within a third of a second.
            spot.x, spot.y, spot.width, spot.height = spot.x + int(x) + 14, spot.y + int(y), 1, 8
            pop.set_halign(Gtk.Align.START)
            inside.set_can_target(False)
            GLib.timeout_add(350, lambda: inside.set_can_target(True))
            moved = Gtk.EventControllerMotion(propagation_phase=Gtk.PropagationPhase.CAPTURE)
            moved.connect("enter", lambda c, mx, my: setattr(pop, "came", (mx, my)))
            moved.connect("motion", lambda c, mx, my: abs(mx - pop.came[0]) + abs(my - pop.came[1]) > 4 and inside.set_can_target(True))
            pop.came = (-99, -99)
            pop.add_controller(moved)
        pop.set_pointing_to(spot)
        began = GLib.get_monotonic_time()

        def closed(p: Gtk.Popover) -> None:
            self.shut_at = GLib.get_monotonic_time()
            if x is not None and GLib.get_monotonic_time() - began < 350_000 and p is self.pop:
                # The tap's second click was not meant. Its button is still down, and
                # the screen gives no new menu the pointer before it is up again.
                GLib.timeout_add(140, lambda: p is self.pop and p.popup() and False)
            else:
                GLib.idle_add(lambda: self.shut_popup(p) and False)
        pop.connect("closed", closed)
        pop.popup()
        return pop

    def closing(self) -> bool:
        """The click that puts a menu away also reaches the tile below it, and is not meant for it."""
        return self.pop is not None or GLib.get_monotonic_time() - getattr(self, "shut_at", 0) < 300_000

    def shut_popup(self, which: Gtk.Popover | None = None) -> None:
        if self.pop and which in (None, self.pop):
            old, self.pop = self.pop, None
            old.unparent()

    def orders(self, button: Gtk.Widget) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        shelf = self.shelf
        signs = {"used": "󰓎", "last": "󰋚", "name": "󰖽", "added": "󰐕", "kind": "󰓹", "colour": "󰏘"}
        pop = None

        def take(sort: str) -> None:
            shelf.choose(sort)
            pop.popdown()
            if sort == "colour":
                self.find_colours()
            self.narrow()
        for sort, title in SORTS[shelf.what]:
            on = sort == shelf.sort
            box.append(pick(signs[sort], title, lambda s=sort: take(s), glyph("󰁝" if shelf.back else "󰁅") if on else None, on))
        box.set_size_request(210, -1)
        pop = self.popup(button, box)

    def find_colours(self) -> None:
        """Wallpapers not looked at yet get their colour in the background."""
        left = [i for i in self.items if i.icon and i.icon not in COLOURS]

        def found(item: Item) -> None:
            item.kind = COLOURS.get(item.icon, "")
            left.remove(item)
            if not left and not self.answered:
                self.narrow()
        for item in list(left):
            thumbnail(item.icon, lambda _t, i=item: found(i))
        for item in self.items:
            item.kind = COLOURS.get(item.icon or "", "")

    def about(self, tile: Gtk.Widget, x: float, y: float) -> None:
        """Right click: what can be done with this one."""
        item, shelf = tile.item, self.shelf
        if item and self.tab == "ssh" and not self.dmenu:
            self.choose(tile.index)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            box.set_size_request(210, -1)
            box.append(pick("󰒋", "Connect", lambda: self.take(item)))
            box.append(pick("󰏫", "Change or delete", lambda: self.server_form(item.key)))
            box.append(pick("󰆏", "Copy the command", lambda: (self.get_clipboard().set(f"ssh {item.key}"), self.shut_popup())))
            self.popup(tile, box, x, y)
            return
        if not item or not item.key or not shelf or (not self.dmenu and self.tab != "apps"):
            return
        self.choose(tile.index)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_size_request(210, -1)
        pop = None

        def hide() -> None:
            shelf.hide(item.key, not shelf.is_hidden(item.key))
            pop.popdown()
            self.show_tools()
            self.narrow(keep=True)

        def close(which: list[str], sure: bool = False) -> None:
            if len(which) > 1 and not sure:
                while child := box.get_first_child():
                    box.remove(child)
                box.append(Gtk.Label(label=f"Close {len(which)} windows of {item.name}?", css_classes=["sure"], wrap=True, max_width_chars=24, xalign=0))
                answers = Gtk.Box(homogeneous=True, spacing=6, margin_top=8, margin_start=4, margin_end=4, margin_bottom=4)
                for title, name, act in (("Cancel", "no", pop.popdown), ("Close", "yes", lambda: close(which, True))):
                    button = Gtk.Button(label=title, css_classes=[name])
                    button.connect("clicked", lambda _b, a=act: a())
                    answers.append(button)
                box.append(answers)
                return
            close_windows(which)
            pop.popdown()
        box.append(pick("󰏌" if item.app or item.folder else "󰄬", "Open" if item.app or item.folder else "Use", lambda: (pop.popdown(), self.take(item))))
        if item.app:
            open_ones = windows_of(item.app)
            many = Gtk.Label(label=str(len(open_ones)), css_classes=["count"], valign=Gtk.Align.CENTER) if open_ones else None
            shut = pick("󰅖", "Close", lambda: close(open_ones), many)
            shut.set_sensitive(bool(open_ones))
            box.append(shut)
        if item.app:
            box.append(pick("󰉋", "Move to folder", lambda: self.pick_folder(tile, item, box), Gtk.Label(label="󰅂", css_classes=["glyph"])))
            if inside := next((f for f in folded(self.items, shelf) if f.folder and item in f.inside), None):
                box.append(pick("󰉒", f"Take out of {inside.name}", lambda: (pop.popdown(), self.into_folder(item.key, ""))))
        if item.folder:
            box.append(pick("󰏫", "Rename", lambda: (setattr(self, "shut_at", 0), self.name_folder(tile, item))))
            box.append(pick("󰉘", "Take apart", lambda: (pop.popdown(), shelf.dissolve(item.key), self.refresh())))
        gone = shelf.is_hidden(item.key)
        box.append(pick("󰈈" if gone else "󰈉", "Show again" if gone else "Hide", hide))
        pop = self.popup(tile, box, x, y)

    # ---- folders ----------------------------------------------------------
    def refresh(self) -> None:
        self.show_tools()
        self.narrow(keep=True)

    def own(self, key: str) -> str:
        """A suite becomes one of the reader's folders as soon as they change it."""
        if not key.startswith("suite:"):
            return key
        made = next(f for f in folded(self.items, self.shelf) if f.key == key)
        new = self.shelf.new_folder(made.name, [i.key for i in made.inside], key.removeprefix("suite:"))
        if self.suite == key:
            self.suite = new
        return new

    def into_folder(self, key: str, folder: str) -> None:
        if not folder:
            there = next((f for f in folded(self.items, self.shelf) if f.folder and any(i.key == key for i in f.inside)), None)
            if there:
                self.own(there.key)
        self.shelf.put(key, self.own(folder) if folder else "")
        self.refresh()

    def pick_folder(self, tile: Gtk.Widget, item: Item, box: Gtk.Box) -> None:
        """The same small window goes on with the folders there are."""
        while child := box.get_first_child():
            box.remove(child)
        there = [f for f in folded(self.items, self.shelf) if f.folder]
        for folder in sorted(there, key=lambda f: f.name.lower()):
            on = item in folder.inside
            box.append(pick("󰉋", folder.name, lambda f=folder: (self.shut_popup(), self.into_folder(item.key, f.key)),
                            glyph("󰄬") if on else None, on))
        box.append(pick("󰉗", "New folder", lambda: self.name_folder(tile, None, [item])))

    def name_folder(self, over: Gtk.Widget, folder: Item | None = None, inside: list[Item] = ()) -> None:
        """Asks for a name: of a new folder, with these programs in it, or a new one for `folder`."""
        kinds = {i.kind for i in inside}
        guess = folder.name if folder else kinds.pop() if len(kinds) == 1 and "Other" not in kinds else "New folder"
        field = Gtk.Entry(text=guess, css_classes=["named"], max_length=40, width_chars=20)

        def done(*_) -> None:
            name = field.get_text().strip()
            if not name:
                return
            if folder:
                self.shelf.rename(self.own(folder.key), name)
            else:
                self.shelf.new_folder(name, [i.key for i in inside])
            self.shut_popup()
            self.refresh()
        field.connect("activate", done)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_size_request(240, -1)
        box.append(Gtk.Label(label="Name of the folder", css_classes=["sure"], xalign=0))
        box.append(field)
        row = Gtk.Box(homogeneous=True, spacing=6, margin_top=8, margin_start=4, margin_end=4, margin_bottom=4)
        for title, names, act in (("Cancel", ["no"], lambda *_: self.shut_popup()), ("Save" if folder else "Create", ["yes", "pos"], done)):
            button = Gtk.Button(label=title, css_classes=names)
            button.connect("clicked", act)
            row.append(button)
        box.append(row)
        pop = self.popup(over, box)
        self.naming = True

        def end(_p) -> None:
            self.naming = False
            if not self.answered:
                self.find.grab_focus()
                self.find.set_position(-1)
        pop.connect("unmap", end)
        field.grab_focus()

    def drag_scroll(self, y: float | None) -> None:
        """Something dragged near the upper or lower edge moves the page."""
        high = self.scroller.get_height()
        self.pulling = 0 if y is None else -14 if y < 70 else 14 if y > high - 70 else 0
        if self.pulling and not self.pull:
            def step() -> bool:
                if self.answered or not self.pulling:
                    self.pull = 0
                    return False
                there = self.scroller.get_vadjustment()
                there.set_value(there.get_value() + self.pulling)
                return True
            self.pull = GLib.timeout_add(16, step)

    def draggable(self, box: Gtk.Widget) -> None:
        """A program can be dragged onto a folder, or onto another program: that makes a folder of both."""
        drag = Gtk.DragSource(actions=Gdk.DragAction.MOVE)

        def prepare(_d, x, y):
            if self.dmenu or self.tab != "apps" or not box.item or not box.item.app:
                return None
            self.shut_popup()
            drag.set_icon(Gtk.WidgetPaintable.new(box.art).get_current_image(), self.art // 2, self.art // 2)
            return Gdk.ContentProvider.new_for_value(f"app:{box.item.key}")
        drag.connect("prepare", prepare)
        drag.connect("drag-begin", lambda *_: (box.add_css_class("gone"), box.set_opacity(0.35)))
        drag.connect("drag-end", lambda *_: (box.remove_css_class("gone"), box.set_opacity(1 if box.item else 0)))
        box.add_controller(drag)
        drop = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)

        def enter(*_):
            if not box.item or self.suite or box.has_css_class("gone") or not (box.item.folder or box.item.app):
                return 0
            box.add_css_class("into")
            return Gdk.DragAction.MOVE
        drop.connect("enter", enter)
        drop.connect("motion", lambda *_: Gdk.DragAction.MOVE if box.has_css_class("into") else 0)
        drop.connect("leave", lambda _d: box.remove_css_class("into"))

        def dropped(_d, value, _x, _y) -> bool:
            box.remove_css_class("into")
            key, item = str(value).removeprefix("app:"), box.item
            dragged = next((i for i in self.items if i.key == key), None)
            if not dragged or not item or item is dragged or self.suite:
                return False
            # After the drop is over: the tiles change under it.
            if item.folder:
                GLib.idle_add(lambda: self.into_folder(key, item.key) and False)
            else:
                GLib.timeout_add(120, lambda: self.name_folder(box, None, [item, dragged]) and False)
            return True
        drop.connect("drop", dropped)
        box.add_controller(drop)

    def bar(self) -> Gtk.Widget:
        row = Gtk.Box(css_classes=["tabs"], homogeneous=True, spacing=4)
        self.buttons = {}
        for name, glyph, title in TABS:
            inside = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
            inside.append(Gtk.Label(label=glyph, css_classes=["glyph"]))
            inside.append(Gtk.Label(label=title))
            button = Gtk.Button(child=inside, css_classes=["tab"], can_focus=False)
            button.connect("clicked", lambda _b, n=name: self.turn(n))
            self.buttons[name] = button
            row.append(button)
        return row

    # ---- contents --------------------------------------------------------
    def fill(self) -> None:
        if self.dmenu:
            self.items = lines(self.asked.get("text", ""), self.layout == "wall")
            if self.shelf and self.shelf.sort == "colour":
                self.find_colours()
        elif self.tab == "files":
            self.items = files(self.folder, self)
            self.trail()
            index_files_soon()
        elif self.tab == "ssh":
            self.items = servers(self)
        else:
            self.items = windows() if self.tab == "windows" else apps()
        self.path.set_visible(not self.dmenu and self.tab == "files")
        for name, button in getattr(self, "buttons", {}).items():
            (button.add_css_class if name == self.tab else button.remove_css_class)("on")
        self.show_tools()
        self.narrow()

    def open_suite(self, key: str = "") -> None:
        """Into a folder, or without one back to all programs, on the tile it came from."""
        came, self.suite = self.suite, key
        if key:
            self.find.set_text("")
        self.show_tools()
        self.narrow()
        if came and not key:
            self.move(next((n for n, i in enumerate(self.flat) if i.key == came), 0))

    def suite_trail(self, name: str = "") -> None:
        self.path.set_visible(bool(self.suite))
        if not self.suite:
            return
        while child := self.path.get_first_child():
            self.path.remove(child)
        back = Gtk.Button(label="󰁍  All programs", css_classes=["step"], can_focus=False)
        back.connect("clicked", lambda _b: self.open_suite())
        out = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)
        out.connect("enter", lambda *_: back.add_css_class("into") or Gdk.DragAction.MOVE)
        out.connect("leave", lambda _d: back.remove_css_class("into"))
        out.connect("drop", lambda _d, value, _x, _y: GLib.idle_add(
            lambda: self.into_folder(str(value).removeprefix("app:"), "") and False) and True)
        back.add_controller(out)
        self.path.append(back)
        self.path.append(Gtk.Label(label="›", css_classes=["slash"]))
        self.path.append(Gtk.Button(label=f"󰉋  {name}", css_classes=["step"], can_focus=False))

    def trail(self) -> None:
        while child := self.path.get_first_child():
            self.path.remove(child)
        home = Path.home()
        steps = [self.folder, *self.folder.parents][::-1]
        if home in steps:
            steps = steps[steps.index(home):]
        for n, step in enumerate(steps[-6:]):
            if n:
                self.path.append(Gtk.Label(label="›", css_classes=["slash"]))
            button = Gtk.Button(label="Home" if step == home else step.name or "/", css_classes=["step"], can_focus=False)
            button.connect("clicked", lambda _b, s=step: self.enter(s))
            self.path.append(button)

    def narrow(self, keep: bool = False) -> None:
        text = self.find.get_text().strip().lower()
        asked = text.split()
        shelf = self.shelf if self.dmenu or self.tab == "apps" else None
        self.nothing.set_label("No servers yet. Ctrl+N adds one" if self.tab == "ssh" and not self.dmenu and not self.items else "Nothing found")
        if self.tab == "files" and not self.dmenu:
            self.narrow_files(text, asked)
            return
        if shelf and not self.dmenu:
            all_items = folded(self.items, shelf)
            suites = {i.key: i for i in all_items if i.folder}
            if asked or self.suite not in suites:
                self.suite = ""
            self.suite_trail(suites[self.suite].name if self.suite else "")
            if self.suite and not suites[self.suite].inside:
                self.nothing.set_label("Nothing in here yet. Drag a program onto the folder, or right click it: Move to folder")
            if not asked:
                self.show_items([("", shelf.ordered(suites[self.suite].inside))] if self.suite else shelf.sections(all_items), keep)
                self.round += 1
                return
        if not asked:
            self.show_items(shelf.sections(self.items) if shelf else [("", self.items)], keep)
            self.round += 1
            return
        folders = list(suites.values()) if shelf and not self.dmenu else []
        shown = [i for i in folders + self.items if fits(i, asked)]
        if shelf and not shelf.all_hidden:      # a hidden one is found when nothing else is
            shown = [i for i in shown if not shelf.is_hidden(i.key)] or shown
        if not self.dmenu or shelf:
            shown.sort(key=lambda i: closeness(i, text))
        if not shown and not self.dmenu and self.tab == "apps":
            command = self.find.get_text().strip()
            if shutil.which(asked[0]):
                shown = [Item(command, "Run this command", Gio.ThemedIcon.new("utilities-terminal"), lambda: launch(command))]
        self.show_items([("", shown)], keep)
        self.round += 1
    def narrow_files(self, text: str, asked: list[str]) -> None:
        """`..` stays the first row; what is selected is the first real one."""
        self.round += 1
        this, first, rest = self.round, self.items[:1], self.items
        if first and first[0].key == "..":
            rest = self.items[1:]
        else:
            first = []
        here = sorted((i for i in rest if fits(i, asked)), key=lambda i: closeness(i, text)) if asked else rest
        self.show_items([("", first + here)], at=len(first))
        if not asked or self.near:
            return

        def look() -> None:
            if this == self.round:
                more = everywhere(self.find.get_text().strip(), self)
                GLib.idle_add(lambda: this == self.round and not self.answered and self.show_items([("", first + more)], at=len(first)) and False)
        # Not one search per letter while somebody types.
        GLib.timeout_add(90, lambda: this == self.round and threading.Thread(target=look, daemon=True).start() and False)

    def rest(self) -> bool:
        self.later = 0
        if self.more and not self.answered:
            self.store.splice(self.store.get_n_items(), 0, self.more)
        self.more = []
        return False

    def show_items(self, sections: list[tuple[str, list[Item]]], keep: bool = False, at: int = 0) -> None:
        if self.later:
            GLib.source_remove(self.later)
            self.later = 0
        rows, self.flat, self.spot = [], [], []
        for title, items in sections:
            if title:
                rows.append(Row([], title=title, top=not rows))
            for start in range(0, len(items), self.columns):
                part = items[start:start + self.columns]
                self.spot += [(len(rows), n) for n in range(len(part))]
                rows.append(Row(part, len(self.flat)))
                self.flat += part
        if keep:
            self.replace_rows(rows, at)
            return
        # GTK prepares 200 rows at once. The first screen comes alone, so it is there sooner.
        now = 40 if self.columns == 1 else 8
        self.store.splice(0, self.store.get_n_items(), rows[:now])
        self.more = rows[now:]
        if self.more:
            self.later = GLib.timeout_add(260 if time.monotonic() - self.born < 0.5 else 30, self.rest)
        self.choose(max(0, min(at, len(self.flat) - 1)))
        self.scroller.get_vadjustment().set_value(0)
        self.pages.set_visible_child_name("list" if self.flat else "none")

    def replace_rows(self, rows: list[Row], _at: int = 0) -> None:
        """The same list with something gone or added, under a page that does not move.

        New rows for all would make GTK look for its place again, and it ended up
        further down. So every row stays and gets its new contents; only the
        difference in number is added or taken away at the end."""
        self.more = []
        many = self.store.get_n_items()
        for n, new in enumerate(rows[:many]):
            old = self.store.get_item(n)
            old.items, old.first, old.title, old.top = new.items, new.first, new.title, new.top
        if len(rows) != many:
            self.store.splice(min(many, len(rows)), max(0, many - len(rows)), rows[many:])
        self.tiles.clear()
        for cell in list(self.cells):
            self.bind(None, cell)
        self.choose(max(0, min(self.at, len(self.flat) - 1)))
        self.pages.set_visible_child_name("list" if self.flat else "none")

    def setup(self, _maker, cell) -> None:
        cell.set_activatable(False)
        cell.set_selectable(False)
        cell.set_focusable(False)
        row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        row.head = Gtk.Label(css_classes=["head"], xalign=0, visible=False)
        row.line = Gtk.Box(homogeneous=True)
        row.tiles = []
        row.append(row.head)
        row.append(row.line)
        cell.set_child(row)

    def tile(self) -> Gtk.Widget:
        pictures = self.layout in ("wall", "shots")
        tall = self.layout == "grid" or pictures
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if tall else Gtk.Orientation.HORIZONTAL, spacing=12 if tall else 14,
                      css_classes=["tile" if tall else "line"], hexpand=True)
        if pictures:
            box.art = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, css_classes=["shot", "art"], overflow=Gtk.Overflow.HIDDEN)
            box.art.set_size_request(-1, 200)
        else:
            box.art = Gtk.Image(pixel_size=self.art, css_classes=["art"])
        box.append(box.art)
        box.plate = None
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, hexpand=True, spacing=1)
        box.title = Gtk.Label(css_classes=["name"], xalign=0.5 if tall else 0, ellipsize=Pango.EllipsizeMode.END,
                             max_width_chars=18 if self.layout == "grid" else -1)
        box.about = Gtk.Label(css_classes=["sub"], xalign=0, ellipsize=Pango.EllipsizeMode.END, visible=not tall)
        box.mark = Gtk.Label(label="󰉋", css_classes=["mark"], visible=False)
        named = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER if tall else Gtk.Align.START)
        named.append(box.mark)
        named.append(box.title)
        text.append(named)
        text.append(box.about)
        box.append(text)
        box.item, box.index = None, -1
        on_click(box, lambda: box.item and not self.closing() and self.take(box.item))
        right = Gtk.GestureClick(button=3)
        right.connect("pressed", lambda _g, _n, x, y: self.about(box, x, y))
        box.add_controller(right)
        if not self.dmenu and not pictures:
            self.draggable(box)
        return box

    def plate(self, box: Gtk.Widget, item: Item) -> None:
        """Up to four programs in twos, more in threes, as small pictures."""
        if box.plate:
            box.remove(box.plate)
        side = 2 if len(item.inside) < 5 else 3
        small = self.art < 50
        room = self.art - (6 if small else 16)
        gap = 2 if small else 4
        box.plate = Gtk.Grid(css_classes=["plate"] + ([] if item.inside else ["bare"]), row_spacing=gap, column_spacing=gap,
                             halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        box.plate.set_size_request(self.art, self.art)
        if not item.inside:
            box.plate.attach(Gtk.Label(label="󰐕", css_classes=["glyph"], hexpand=True, vexpand=True), 0, 0, 1, 1)
        for n, one in enumerate(self.shelf.ordered(item.inside)[:side * side]):
            picture = Gtk.Image(pixel_size=(room - gap * (side - 1)) // side)
            self.draw(picture, one.icon)
            box.plate.attach(picture, n % side, n // side, 1, 1)
        box.insert_child_after(box.plate, box.art)

    @staticmethod
    def draw(picture: Gtk.Image, icon) -> None:
        if isinstance(icon, str):
            picture.set_from_file(icon) if icon.startswith("/") else picture.set_from_icon_name(icon)
        elif icon:
            picture.set_from_gicon(icon)

    def bind(self, _maker, cell) -> None:
        row, box = cell.get_item(), cell.get_child()
        self.cells.add(cell)
        box.head.set_visible(bool(row.title))
        box.head.set_text(row.title)
        (box.head.add_css_class if row.top else box.head.remove_css_class)("first")
        box.line.set_visible(not row.title)
        while row.items and len(box.tiles) < self.columns:
            box.tiles.append(self.tile())
            box.line.append(box.tiles[-1])
        for n, tile in enumerate(box.tiles):
            item = row.items[n] if n < len(row.items) else None
            tile.set_opacity(1 if item else 0)
            tile.set_can_target(item is not None)
            tile.item, tile.index = item, row.first + n if item else -1
            if item:
                self.tiles[tile.index] = tile
                self.dress(tile, item, n)

    def dress(self, box: Gtk.Widget, item: Item, column: int) -> None:
        box.title.set_text(item.name)
        box.about.set_text(item.sub)
        box.about.set_visible(bool(item.sub) and self.layout not in ("grid", "wall", "shots"))
        if isinstance(box.art, Gtk.Picture):
            box.art.set_paintable(None)
            if item.icon:
                thumbnail(item.icon, lambda texture: box.item is item and box.art.set_paintable(texture))
        else:
            box.art.set_visible(item.icon is not None and not item.folder)
            self.draw(box.art, item.icon)
            box.mark.set_visible(item.folder)
            if item.folder:
                self.plate(box, item)
            elif box.plate:
                box.remove(box.plate)
                box.plate = None
        for name in list(box.get_css_classes()):
            if name in ("fresh", "sel", "away", "into", "gone") or name.startswith("late"):
                box.remove_css_class(name)
        if box.index == self.at:
            box.add_css_class("sel")
        if self.shelf and item.key and self.shelf.is_hidden(item.key):
            box.add_css_class("away")
        if self.columns > 1 and time.monotonic() - self.born < 0.25:
            box.add_css_class("fresh")
            box.add_css_class(f"late{min(13, self.spot[box.index][0] * 2 + column)}")

    def unbind(self, _maker, cell) -> None:
        self.cells.discard(cell)
        for tile in cell.get_child().tiles:
            if self.tiles.get(tile.index) is tile:
                del self.tiles[tile.index]
            tile.item, tile.index = None, -1

    # ---- moving and choosing ----------------------------------------------
    def turn(self, name: str) -> None:
        self.tab, self.suite = name, ""
        self.find.set_text("")
        self.fill()

    def turn_by(self, by: int) -> None:
        names = [t[0] for t in TABS]
        self.turn(names[(names.index(self.tab) + by) % len(names)])

    def enter(self, folder: Path) -> None:
        self.folder = folder
        self.find.set_text("")
        self.fill()

    def choose(self, index: int) -> None:
        if old := self.tiles.get(self.at):
            old.remove_css_class("sel")
        self.at = index
        if new := self.tiles.get(index):
            new.add_css_class("sel")

    def move(self, by: int = 0, rows: int = 0) -> None:
        if not self.flat:
            return
        to = max(0, min(len(self.flat) - 1, self.at + by))
        if rows:        # the same column some lines away; the titles of groups do not count
            lines_ = sorted({row for row, _ in self.spot})
            row, column = self.spot[self.at]
            aim = lines_[max(0, min(len(lines_) - 1, lines_.index(row) + rows))]
            to = max(n for n, (r, c) in enumerate(self.spot) if r == aim and c <= column)
        self.choose(to)
        if self.layout != "power":
            row = self.spot[to][0]
            if row >= self.store.get_n_items():
                GLib.source_remove(self.later)
                self.rest()
            above = row and self.store.get_item(row - 1).title
            if above:
                self.list.scroll_to(row - 1, Gtk.ListScrollFlags.NONE, None)
            self.list.scroll_to(row, Gtk.ListScrollFlags.NONE, None)

    def key(self, _c, key, _code, state) -> bool:
        if self.naming:
            if key == Gdk.KEY_Escape:
                self.shut_popup()
                return True
            return False
        control = bool(state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(state & Gdk.ModifierType.ALT_MASK)
        row = self.columns
        if self.layout == "power" and not (control or alt):
            letter = chr(Gdk.keyval_to_unicode(key)).lower()
            if item := next((i for i in self.flat if i.key == letter), None):
                self.take(item)
                return True
        lines_ = {Gdk.KEY_Down: 1, Gdk.KEY_Up: -1, Gdk.KEY_Page_Down: 4, Gdk.KEY_Page_Up: -4}
        steps = {}
        if alt or control:
            lines_ |= {Gdk.KEY_j: 1, Gdk.KEY_k: -1}
        tabs = not self.dmenu and self.layout not in ("grid", "power")
        if alt and not tabs:
            steps |= {Gdk.KEY_h: -1, Gdk.KEY_l: 1}
        # Left and right belong to the text once there is some, until Tab or an
        # arrow goes into the list. Typing goes back to the text.
        if row > 1 and (self.in_list or not self.find.get_text()):
            steps |= {Gdk.KEY_Right: 1, Gdk.KEY_Left: -1}
        if self.suite and (key == Gdk.KEY_Escape or key == Gdk.KEY_BackSpace and not self.find.get_text()):
            self.open_suite()
        elif key == Gdk.KEY_Escape:
            self.answer(1)
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.take(None if control else self.flat[self.at] if self.at < len(self.flat) else None)
        elif key == Gdk.KEY_Menu or (key == Gdk.KEY_F10 and state & Gdk.ModifierType.SHIFT_MASK):
            if tile := self.tiles.get(self.at):
                self.about(tile, tile.get_width() / 2, tile.get_height() / 2)
        elif alt and tabs and key in (Gdk.KEY_h, Gdk.KEY_l):
            self.turn_by(1 if key == Gdk.KEY_l else -1)
        elif control and key == Gdk.KEY_g and tabs and self.tab == "files":
            self.scope()
        elif control and key == Gdk.KEY_n and tabs and self.tab == "ssh":
            self.server_form()
        elif control and key == Gdk.KEY_n and not self.dmenu and self.tab == "apps" and self.layout != "power" and not self.suite:
            self.name_folder(self.tools)
        elif key in lines_:
            self.into_list(True)
            self.move(rows=lines_[key])
        elif key in steps:
            self.move(steps[key])
        elif key in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            if control and tabs:
                self.turn_by(-1 if key == Gdk.KEY_ISO_Left_Tab else 1)
            else:
                self.into_list(not self.in_list)
        elif key == Gdk.KEY_BackSpace and self.tab == "files" and not self.dmenu and not self.find.get_text():
            self.enter(self.folder.parent)
        else:
            if self.in_list and not (control or alt) and (Gdk.keyval_to_unicode(key) or key == Gdk.KEY_BackSpace):
                self.into_list(False)
            return False
        return True

    def into_list(self, on: bool) -> None:
        self.in_list = on
        (self.body.add_css_class if on else self.body.remove_css_class)("in-list")

    def outside(self, _gesture, _n, x, y) -> None:
        if self.layout in ("grid", "power"):
            hit = self.get_child().pick(x, y, Gtk.PickFlags.DEFAULT)
            while hit:
                if hit is self.find or {"tile", "field", "square", "path"} & set(hit.get_css_classes()):
                    return
                hit = hit.get_parent()
            self.open_suite() if self.suite else self.answer(1)
        else:
            ok, box = self.body.compute_bounds(self.get_child())
            if ok and not (box.get_x() <= x <= box.get_x() + box.get_width() and box.get_y() <= y <= box.get_y() + box.get_height()):
                self.answer(1)

    def take(self, item: Item | None) -> None:
        if item and item.folder:
            self.open_suite(item.key)
            return
        if self.dmenu:
            text = item.raw if item else self.find.get_text()
            if item and self.shelf:
                self.shelf.opened(item.key)
            self.answer(0 if text else 1, text)
        elif item:
            into = self.tab == "files"
            before = self.folder
            item.act()
            if not (into and self.folder != before):        # a folder opens inside the menu
                self.answer(0)

    def answer(self, code: int, text: str = "") -> None:
        if self.answered:
            return
        self.answered = True
        self.reply(code, text)
        self.shut_popup()
        if self.later:
            GLib.source_remove(self.later)
            self.later = 0
        self.destroy()
        self.items, self.flat, self.tiles, self.store = [], [], {}, None
        GLib.timeout_add_seconds(2, tidy)


def tidy() -> bool:
    """Give the memory of a closed menu back; this process lives for days."""
    gc.collect()
    CDLL(None).malloc_trim(0)
    return False


# ---- the process -----------------------------------------------------------
class Server(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="dev.blackwall.launcher", flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.menu: Menu | None = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.hold()
        self.style = follow(css)
        Gtk.Settings.get_default().set_property("gtk-icon-theme-name", "Papirus")
        Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(str(Path(__file__).resolve().parents[1] / "icons"))
        RUN.mkdir(parents=True, exist_ok=True)
        SOCKET.unlink(missing_ok=True)
        self.door = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.door.bind(str(SOCKET))
        SOCKET.chmod(0o600)
        self.door.listen(8)
        threading.Thread(target=self.listen, daemon=True).start()
        installed()                 # reads the icons' places once, so the first menu is quick too
        GLib.timeout_add(1500, self.warm)
        self.watch = Gio.AppInfoMonitor.get()
        self.watch.connect("changed", lambda *_: INSTALLED.clear())

    def warm(self) -> bool:
        """The first menu costs over a second: icons and shaders are read then. One nobody sees pays for it."""
        if not self.menu:
            menu = Menu(self, {"layout": "grid", "show": "drun", "unseen": True}, lambda *_: None)
            menu.present()
            GLib.timeout_add(700, lambda: menu.answer(1) and False)
        return False

    def do_activate(self):
        pass

    def listen(self) -> None:
        while True:
            line, _ = self.door.accept()
            threading.Thread(target=self.serve, args=(line,), daemon=True).start()

    def serve(self, line: socket.socket) -> None:
        try:
            line.settimeout(5)
            data = b""
            while part := line.recv(65536):
                data += part
            asked = json.loads(data)
        except (OSError, ValueError):
            line.close()
            return

        def reply(code: int, text: str) -> None:
            try:
                line.sendall(json.dumps({"code": code, "text": text}).encode())
            except OSError:
                pass
            line.close()
        GLib.idle_add(lambda: self.show(asked, reply, line) and False)

    def show(self, asked: dict, reply, line: socket.socket) -> None:
        if self.menu and not self.menu.answered:
            old = self.menu.asked
            self.menu.answer(1)
            # The same key again closes the menu.
            if not asked.get("dmenu") and old.get("layout") == asked.get("layout") and (old.get("show"), old.get("title")) == (asked.get("show"), asked.get("title")):
                return reply(1, "")
        menu = self.menu = (Spot if asked.get("layout") in spot.KINDS else Menu)(self, asked, reply)
        menu.present()
        # Nobody left to answer: a menu does not outlive the program that asked.
        GLib.timeout_add(500, lambda: self.orphan(menu, line))

    @staticmethod
    def orphan(menu: Menu, line: socket.socket) -> bool:
        """Looks twice a second while a menu is open, and closes it when its caller is gone."""
        if menu.answered:
            return False
        watch = select.poll()
        watch.register(line, 0)             # a hang-up is always reported
        if not watch.poll(0):
            return True
        menu.answer(1)
        return False


def main() -> int:
    return Server().run([])
