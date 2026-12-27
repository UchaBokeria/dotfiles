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

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, Pango  # noqa: E402
from gi.repository import Gtk4LayerShell as Layer  # noqa: E402

from blackwall_theme.live import follow  # noqa: E402

from .kit import EASE, glide, on_click  # noqa: E402

RUN = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "blackwall"
SOCKET = RUN / "launcher.sock"
STATE = Path(os.environ.get("BW_SETTINGS_DIR") or Path.home() / ".local/state/blackwall")
COUNTS = STATE / "launched.json"
THUMBS = Path.home() / ".cache/blackwall/thumbs"
OWN = {"blackwall-settings.desktop": 40, "blackwall-system.desktop": 30, "blackwall-reminders.desktop": 25}
TABS = [("apps", "󰀻", "Apps"), ("files", "󰉋", "Files"), ("windows", "󰖯", "Windows")]
LAYOUTS = {     # columns, icon size, width, height
    "grid": (7, 76, 0, 0), "list": (1, 30, 700, 560), "compact": (1, 24, 560, 440),
    "wall": (3, 0, 1240, 820), "shots": (3, 0, 1240, 780),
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
gridview {{ background: transparent; padding: 4px; }}
gridview > child, gridview > child:selected, gridview > child:hover {{ background: transparent; border: none; box-shadow: none; padding: 0; }}
.line {{ border-radius: 14px; padding: 8px 14px; margin: 1px 4px; transition: background 140ms {EASE}; }}
.line:hover {{ background: {t.hover.css}; }}
gridview > child:selected .line {{ background: {t.accent_lo.css}; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.tile {{ border-radius: 24px; padding: 20px 8px 14px 8px; margin: 5px; transition: background 180ms {EASE}; }}
.tile .art {{ transition: transform 260ms {EASE}; -gtk-icon-shadow: 0 6px 14px rgba(0,0,0,0.35); }}
.tile:hover {{ background: {t.hover.css}; }}
.tile:hover image.art, gridview > child:selected .tile image.art {{ transform: scale(1.09); }}
gridview > child:selected .tile {{ background: {t.accent_lo.css}; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.fresh {{ animation: rise 340ms {EASE} both; }}
{"".join(f".late{n} {{ animation-delay: {n * 22}ms; }}" for n in range(14))}
.name {{ font-weight: 500; color: {t.fg.css}; }}
.tile .name {{ font-size: {t.size(14)}; }}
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
    def __init__(self, name: str, sub: str = "", icon=None, act=None, raw: str = "", words: str = "", weight: float = 0):
        super().__init__()
        self.name, self.sub, self.icon, self.act, self.raw = name, sub, icon, act, raw or name
        self.words = f"{name} {sub} {words}".lower()
        self.weight = weight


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
    launch(f"gtk-launch {GLib.shell_quote(app.get_id())}")


def apps() -> list[Item]:
    seen = counts()
    out = []
    for app in Gio.AppInfo.get_all():
        if app.should_show():
            weight = max(seen.get(app.get_id(), 0), OWN.get(app.get_id(), 0))
            out.append(Item(app.get_display_name(), app.get_description() or "", app.get_icon(),
                            lambda a=app: open_app(a), words=" ".join(app.get_keywords() or []), weight=weight))
    return sorted(out, key=lambda i: (-i.weight, i.name.lower()))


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


def files(folder: Path, menu) -> list[Item]:
    try:
        found = sorted(os.scandir(folder), key=lambda e: (not os.path.isdir(e.path), e.name.startswith("."), e.name.lower()))
    except OSError:
        return []
    out = []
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


def deeper(folder: Path, text: str, menu) -> list[Item]:
    """Files further down whose name holds the text."""
    tool = shutil.which("fd")
    if not tool:
        return []
    try:
        said = subprocess.run([tool, "--fixed-strings", "--ignore-case", "--max-results", "60", "--min-depth", "2", "--", text, str(folder)],
                              capture_output=True, text=True, timeout=4).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    out = []
    for line in said.splitlines():
        path = Path(line)
        place = str(path.parent.relative_to(folder))
        if path.is_dir():
            out.append(Item(path.name, place, Gio.ThemedIcon.new("folder"), lambda p=path: menu.enter(p)))
        else:
            out.append(Item(path.name, place, picture_of(path), lambda p=path: open_path(p)))
    return out


def windows() -> list[Item]:
    try:
        said = json.loads(subprocess.run(["hyprctl", "clients", "-j"], capture_output=True, text=True, timeout=2).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    icons = {}
    for app in Gio.AppInfo.get_all():
        for name in (app.get_startup_wm_class(), (app.get_id() or "").removesuffix(".desktop")):
            if name:
                icons.setdefault(name.lower(), app.get_icon())
    out = []
    for w in sorted(said, key=lambda w: w.get("focusHistoryID", 99)):
        if w.get("mapped") and w.get("class"):
            go = f'hl.dsp.focus({{ window = "address:{w["address"]}" }})'
            out.append(Item(w["title"] or w["class"], f"{w['class']}  ·  {w['workspace']['name']}",
                            icons.get(w["class"].lower()) or Gio.ThemedIcon.new(w["class"].lower()),
                            lambda g=go: subprocess.Popen(["hyprctl", "dispatch", g], stdout=subprocess.DEVNULL)))
    return out


def lines(text: str) -> list[Item]:
    """dmenu lines, with rofi's way of naming an icon."""
    out = []
    for line in text.split("\n"):
        if not line:
            continue
        name, _, more = line.partition("\0")
        icon = more.split("\x1f")[1] if more.startswith("icon\x1f") else None
        shown = re.sub(r"^\d+\t", "", name)         # cliphist's number is for the script, not for the reader
        out.append(Item(shown.replace("\t", "  "), icon=icon, raw=name))
    return out


# ---- pictures --------------------------------------------------------------
WORK = ThreadPoolExecutor(max_workers=4)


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
            texture = Gdk.Texture.new_from_filename(str(kept))
        except (OSError, GLib.Error):
            return
        GLib.idle_add(lambda: then(texture) and False)
    WORK.submit(work)


# ---- the window ------------------------------------------------------------
class Menu(Gtk.Window):
    def __init__(self, app, asked: dict, reply):
        super().__init__(application=app, css_classes=["menu"], decorated=False)
        self.reply, self.asked = reply, asked
        self.answered = False
        self.dmenu = asked.get("dmenu", False)
        self.layout = asked.get("layout") if asked.get("layout") in LAYOUTS else "list"
        self.tab = {"drun": "apps", "filebrowser": "files", "window": "windows"}.get(asked.get("show", ""), "apps")
        self.folder = Path(os.path.expanduser(asked.get("folder") or "~"))
        self.columns, self.art, width, height = LAYOUTS[self.layout]
        self.born = time.monotonic()
        self.round = 0
        self.items: list[Item] = []

        Layer.init_for_window(self)
        Layer.set_namespace(self, "bw_launcher")
        Layer.set_layer(self, Layer.Layer.OVERLAY)
        Layer.set_exclusive_zone(self, -1)
        Layer.set_keyboard_mode(self, Layer.KeyboardMode.EXCLUSIVE)
        for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(self, edge, True)

        place = Gdk.Display.get_default().get_monitors().get_item(0).get_geometry()
        self.find = Gtk.Text(css_classes=["find"], hexpand=True,
                             placeholder_text=asked.get("placeholder") or ("Search" if not self.dmenu or asked.get("text") else ""))
        self.find.set_text(asked.get("filter", ""))
        self.find.connect("changed", lambda *_: self.narrow())
        field = Gtk.Box(css_classes=["field"], spacing=4)
        field.append(Gtk.Label(label="󰍉" if not self.dmenu or asked.get("text") else "󰏫", css_classes=["glyph"]))
        if self.dmenu and asked.get("prompt"):
            field.append(Gtk.Label(label=asked["prompt"], css_classes=["what"], margin_start=8, ellipsize=Pango.EllipsizeMode.END, max_width_chars=32))
        field.append(self.find)

        self.store = Gio.ListStore(item_type=Item)
        self.chosen = Gtk.SingleSelection(model=self.store, autoselect=True)
        maker = Gtk.SignalListItemFactory()
        maker.connect("setup", self.setup)
        maker.connect("bind", self.bind)
        if self.layout == "grid":
            self.columns = max(3, min(9, int(place.width * 0.8 // 205)))
        self.grid = Gtk.GridView(model=self.chosen, factory=maker, min_columns=self.columns, max_columns=self.columns,
                                 can_focus=False)
        self.scroller = Gtk.ScrolledWindow(child=self.grid, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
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
        if self.layout == "grid":
            field.set_halign(Gtk.Align.CENTER)
            field.set_size_request(460, -1)
            body.append(field)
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
        self.fill()
        self.find.grab_focus()
        self.find.set_position(-1)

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
            self.items = lines(self.asked.get("text", ""))
        elif self.tab == "files":
            self.items = files(self.folder, self)
            self.trail()
        else:
            self.items = windows() if self.tab == "windows" else apps()
        self.path.set_visible(not self.dmenu and self.tab == "files")
        for name, button in getattr(self, "buttons", {}).items():
            (button.add_css_class if name == self.tab else button.remove_css_class)("on")
        self.narrow()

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

    def narrow(self) -> None:
        text = self.find.get_text().strip().lower()
        asked = text.split()
        shown = [i for i in self.items if fits(i, asked)] if asked else list(self.items)
        if asked and not self.dmenu:
            shown.sort(key=lambda i: closeness(i, text))
            if not shown and self.tab == "apps":
                command = self.find.get_text().strip()
                if shutil.which(asked[0]):
                    shown = [Item(command, "Run this command", Gio.ThemedIcon.new("utilities-terminal"), lambda: launch(command))]
        self.show_items(shown)
        self.round += 1
        if self.tab == "files" and not self.dmenu and len(text) >= 3:
            this = self.round

            def look():
                more = deeper(self.folder, text, self)
                GLib.idle_add(lambda: this == self.round and more and self.show_items(shown + more, keep=True) and False)
            threading.Thread(target=look, daemon=True).start()

    def show_items(self, shown: list[Item], keep: bool = False) -> None:
        was = self.chosen.get_selected() if keep else 0
        self.store.splice(0, self.store.get_n_items(), shown)
        if shown:
            self.chosen.set_selected(min(was, len(shown) - 1) if was != Gtk.INVALID_LIST_POSITION else 0)
            if not keep:
                self.scroller.get_vadjustment().set_value(0)
        self.pages.set_visible_child_name("list" if shown else "none")

    def setup(self, _maker, cell) -> None:
        pictures = self.layout in ("wall", "shots")
        tall = self.layout == "grid" or pictures
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if tall else Gtk.Orientation.HORIZONTAL, spacing=12 if tall else 14,
                      css_classes=["tile" if tall else "line"])
        if pictures:
            box.art = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, css_classes=["shot", "art"], overflow=Gtk.Overflow.HIDDEN)
            box.art.set_size_request(-1, 200)
        else:
            box.art = Gtk.Image(pixel_size=self.art, css_classes=["art"])
        box.append(box.art)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, hexpand=True, spacing=1)
        box.title = Gtk.Label(css_classes=["name"], xalign=0.5 if tall else 0, ellipsize=Pango.EllipsizeMode.END,
                             max_width_chars=18 if self.layout == "grid" else -1)
        box.about = Gtk.Label(css_classes=["sub"], xalign=0, ellipsize=Pango.EllipsizeMode.END, visible=not tall)
        text.append(box.title)
        text.append(box.about)
        box.append(text)
        on_click(box, lambda: self.take(cell.get_item()))
        cell.set_child(box)

    def bind(self, _maker, cell) -> None:
        item, box = cell.get_item(), cell.get_child()
        box.title.set_text(item.name)
        box.about.set_text(item.sub)
        box.about.set_visible(bool(item.sub) and self.layout not in ("grid", "wall", "shots"))
        if isinstance(box.art, Gtk.Picture):
            box.art.set_paintable(None)
            if item.icon:
                thumbnail(item.icon, lambda texture: cell.get_item() is item and box.art.set_paintable(texture))
        else:
            box.art.set_visible(item.icon is not None)
            if isinstance(item.icon, str):
                box.art.set_from_file(item.icon) if item.icon.startswith("/") else box.art.set_from_icon_name(item.icon)
            elif item.icon:
                box.art.set_from_gicon(item.icon)
        for name in list(box.get_css_classes()):
            if name == "fresh" or name.startswith("late"):
                box.remove_css_class(name)
        if self.columns > 1 and time.monotonic() - self.born < 0.5:
            place = cell.get_position()
            box.add_css_class("fresh")
            box.add_css_class(f"late{min(13, place // self.columns * 2 + place % self.columns)}")

    # ---- moving and choosing ----------------------------------------------
    def turn(self, name: str) -> None:
        self.tab = name
        self.find.set_text("")
        self.fill()

    def enter(self, folder: Path) -> None:
        self.folder = folder
        self.find.set_text("")
        self.fill()

    def move(self, by: int) -> None:
        many = self.store.get_n_items()
        if many:
            to = max(0, min(many - 1, self.chosen.get_selected() + by))
            self.grid.scroll_to(to, Gtk.ListScrollFlags.SELECT, None)

    def key(self, _c, key, _code, state) -> bool:
        control = bool(state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(state & Gdk.ModifierType.ALT_MASK)
        row = self.columns
        steps = {Gdk.KEY_Down: row, Gdk.KEY_Up: -row, Gdk.KEY_Page_Down: row * 4, Gdk.KEY_Page_Up: -row * 4}
        if alt or control:
            steps |= {Gdk.KEY_j: row, Gdk.KEY_k: -row}
        if alt:
            steps |= {Gdk.KEY_h: -1, Gdk.KEY_l: 1}
        # Left and right belong to the text once there is some.
        if row > 1 and not self.find.get_text():
            steps |= {Gdk.KEY_Right: 1, Gdk.KEY_Left: -1}
        if key == Gdk.KEY_Escape:
            self.answer(1)
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.take(None if control else self.chosen.get_selected_item())
        elif key in steps:
            self.move(steps[key])
        elif key in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            back = key == Gdk.KEY_ISO_Left_Tab
            if self.dmenu or self.layout == "grid":
                self.move(-1 if back else 1)
            else:
                names = [t[0] for t in TABS]
                self.turn(names[(names.index(self.tab) + (-1 if back else 1)) % len(names)])
        elif key == Gdk.KEY_BackSpace and self.tab == "files" and not self.dmenu and not self.find.get_text():
            self.enter(self.folder.parent)
        else:
            return False
        return True

    def outside(self, _gesture, _n, x, y) -> None:
        if self.layout == "grid":
            hit = self.get_child().pick(x, y, Gtk.PickFlags.DEFAULT)
            while hit:
                if hit is self.find or "tile" in hit.get_css_classes() or "field" in hit.get_css_classes():
                    return
                hit = hit.get_parent()
            self.answer(1)
        else:
            ok, box = self.body.compute_bounds(self.get_child())
            if ok and not (box.get_x() <= x <= box.get_x() + box.get_width() and box.get_y() <= y <= box.get_y() + box.get_height()):
                self.answer(1)

    def take(self, item: Item | None) -> None:
        if self.dmenu:
            text = item.raw if item else self.find.get_text()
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
        self.destroy()
        self.items, self.store = [], None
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
        apps()                      # reads the icons' places once, so the first menu is quick too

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
            if not asked.get("dmenu") and old.get("layout") == asked.get("layout") and old.get("show") == asked.get("show"):
                return reply(1, "")
        menu = self.menu = Menu(self, asked, reply)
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
