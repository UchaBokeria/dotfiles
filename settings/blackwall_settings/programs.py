"""One page for all programs: find, install, remove, update.

Typing suggests names at once, from the lists pacman and yay keep on the disk;
Tab completes like the shell. Work itself runs in a terminal, where pacman says
what it will do and asks.
"""
from __future__ import annotations

import subprocess
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, GObject, Gtk, Pango  # noqa: E402

from .kit import glide  # noqa: E402
from .shelf import Shelf  # noqa: E402
from .packages import MOST, available, complete, suggest  # noqa: E402

SHOW = [("all", "All"), ("installed", "Installed"), ("updates", "Updates"), ("new", "Not installed")]
SORT = [("best", "Best match"), ("name", "Name"), ("size", "Size"), ("date", "Newest here")]


def css(t) -> str:
    return f"""
.programs {{ padding: 26px 30px 18px 30px; }}
.programs .find {{ background: {t.sunken_deep.css}; border: none; border-radius: 999px; padding: 6px 18px; min-height: 32px; color: {t.fg.css};
                   font-size: {t.size(15)}; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.programs .find:focus-within {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.programs listview {{ background: transparent; color: {t.fg.css}; }}
.programs listview > row {{ background: transparent; padding: 0; border-radius: {t.r_md}; }}
.programs listview > row:hover {{ background: {t.hover.css}; }}
.programs .line {{ padding: 9px 14px; min-height: 36px; }}
.programs .chip {{ background: {t.sunken_deep.css}; color: {t.muted.css}; border-radius: 999px; padding: 1px 9px; font-size: {t.size(11)}; font-weight: 600; }}
.programs .chip.here {{ background: {t.accent_lo.css}; color: {t.accent.css}; }}
.programs .kind {{ padding: 14px 14px 4px 14px; font-size: {t.size(12)}; font-weight: 600; color: {t.muted.css}; }}
.programs check {{ background: {t.sunken_deep.css}; border: none; border-radius: 8px; min-width: 20px; min-height: 20px; box-shadow: inset 0 0 0 1px {t.rim.css}; color: transparent; }}
.programs check:checked {{ background: {t.accent.css}; color: {t.on_accent.css}; box-shadow: none; }}
.programs .bar {{ background: {t.raised_hi.css}; border-radius: 999px; padding: 8px 10px 8px 20px; margin-top: 10px; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.programs .none {{ color: {t.muted.css}; padding: 40px; }}
.programs .group-by.on {{ background: {t.accent_lo.css}; color: {t.accent.css}; }}
"""


def out(*cmd, timeout: float = 60) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


class Item(GObject.Object):
    def __init__(self, name="", place="", about="", here=False, mb=0.0, date=0, update="", kind=""):
        super().__init__()
        self.name, self.place, self.about, self.here = name, place, about, here
        self.mb, self.date, self.update, self.kind = mb, date, update, kind


class Programs(Gtk.Box):
    def __init__(self, window, book):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12, css_classes=["programs"])
        self.window, self.book = window, book
        self.everything: dict[str, tuple[str, str]] = {}
        self.mine: dict[str, dict] = {}
        self.here: set[str] = set()
        self.updates: dict[str, dict] = {}
        self.chosen: set[str] = set()
        kept = Shelf.read().get("programs", {})
        self.which, self.sort, self.grouped = "all", kept.get("sort") if kept.get("sort") in dict(SORT) else "best", bool(kept.get("group"))
        self.asked = self.busy = 0
        self.loaded = False

        top = Gtk.Box(spacing=12)
        top.append(Gtk.Label(label="Programs", css_classes=["title"], xalign=0, hexpand=True))
        self.spin = Gtk.Spinner(valign=Gtk.Align.CENTER)
        top.append(self.spin)
        again = Gtk.Button(label="Look again", css_classes=["push"], valign=Gtk.Align.CENTER, tooltip_text="Ask the servers for updates now")
        again.connect("clicked", lambda *_: self.load(True))
        self.all_new = Gtk.Button(label="Update everything", css_classes=["push", "go"], valign=Gtk.Align.CENTER,
                                  tooltip_text="Packages, the rice and the AI tools, with a snapshot first.\nArch is made to be updated as a whole, never one package alone")
        self.all_new.connect("clicked", lambda *_: book.job("update")())
        top.append(again)
        top.append(self.all_new)
        self.append(top)

        self.field = Gtk.Text(placeholder_text="A name, or what it does. Tab completes", css_classes=["find"])
        self.field.connect("changed", lambda *_: self.typed())
        self.field.connect("activate", lambda *_: self.enter())
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.field.add_controller(keys)
        self.append(self.field)

        tools = Gtk.Box(spacing=10)
        pills = Gtk.Box(css_classes=["pills"], valign=Gtk.Align.CENTER)
        self.pills = {}
        for key, title in SHOW:
            pill = Gtk.Button(label=title, css_classes=["pill"], can_focus=False)
            pill.connect("clicked", lambda _b, k=key: self.view(k))
            self.pills[key] = pill
            pills.append(pill)
        tools.append(pills)
        tools.append(Gtk.Box(hexpand=True))
        self.by = Gtk.Button(label="Group", css_classes=["push", "group-by"], tooltip_text="Together by where they come from", can_focus=False)
        self.by.connect("clicked", lambda *_: self.group())
        self.order = Gtk.DropDown.new_from_strings([title for _, title in SORT])
        self.order.set_selected([key for key, _ in SORT].index(self.sort))
        if self.grouped:
            self.by.add_css_class("on")
        self.order.connect("notify::selected", lambda *_: self.sorted_by(SORT[self.order.get_selected()][0]))
        tools.append(self.by)
        tools.append(self.order)
        self.append(tools)

        self.store = Gio.ListStore(item_type=Item)
        lines = Gtk.SignalListItemFactory()
        lines.connect("setup", self.setup)
        lines.connect("bind", self.bind)
        lines.connect("unbind", self.unbind)
        self.list = Gtk.ListView(model=Gtk.NoSelection(model=self.store), factory=lines, single_click_activate=True)
        self.list.connect("activate", lambda _l, at: self.toggle(self.store.get_item(at)))
        self.scroll = Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        glide(self.scroll)
        self.none = Gtk.Label(css_classes=["none"], wrap=True, justify=Gtk.Justification.CENTER, valign=Gtk.Align.START)
        self.both = Gtk.Stack(vexpand=True)
        self.both.add_named(self.scroll, "list")
        self.both.add_named(self.none, "none")
        card = Gtk.Box(css_classes=["card"], overflow=Gtk.Overflow.HIDDEN)
        self.both.set_hexpand(True)
        card.append(self.both)
        self.append(card)

        self.bar = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_UP)
        inside = Gtk.Box(spacing=8, css_classes=["bar"])
        self.count = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        clear = Gtk.Button(label="Clear", css_classes=["push", "neg"])
        clear.connect("clicked", lambda *_: self.clear())
        self.remove_them, self.install_them = Gtk.Button(css_classes=["push", "neg"]), Gtk.Button(css_classes=["push", "go"])
        self.remove_them.connect("clicked", lambda *_: self.work("remove", True))
        self.install_them.connect("clicked", lambda *_: self.work("install", False))
        for part in (self.count, clear, self.remove_them, self.install_them):
            inside.append(part)
        self.bar.set_child(inside)
        self.append(self.bar)
        self.tools, self.again = tools, again
        self.view("all")

    def fit(self, narrow: bool) -> None:
        self.tools.set_orientation(Gtk.Orientation.VERTICAL if narrow else Gtk.Orientation.HORIZONTAL)
        self.again.set_visible(not narrow)

    # ---- what there is -------------------------------------------------------
    def load(self, fresh: bool = False) -> None:
        """The disk answers at once; the servers, about updates, take seconds."""
        self.waits(1)

        def disk():
            everything = available(out("pacman", "-Ss"), out("yay", "-Pc"))
            here = set(out("pacman", "-Qq").split())
            mine = {p["name"]: p for p in self.book._json("installed", "--json")}
            GLib.idle_add(lambda: self.learned(everything, here, mine))

        def servers():
            found = {p["name"]: p for p in self.book.updates(fresh).get("list", [])}
            GLib.idle_add(lambda: self.waiting(found))
        threading.Thread(target=disk, daemon=True).start()
        threading.Thread(target=servers, daemon=True).start()

    def waits(self, more: int) -> None:
        self.busy = max(0, self.busy + more)
        self.spin.set_spinning(self.busy > 0)

    def learned(self, everything, here, mine) -> bool:
        if everything:
            self.everything = everything
        self.here, self.mine, self.loaded = here, mine, True
        self.draw(keep=True)
        return False

    def waiting(self, found) -> bool:
        self.waits(-1)
        self.updates = found
        n = len(found)
        self.pills["updates"].set_label(f"Updates {n}" if n else "Updates")
        self.all_new.set_label(f"Update everything ({n})" if n else "Update everything")
        self.draw(keep=True)
        return False

    # ---- typing ---------------------------------------------------------------
    def key(self, _c, key, _code, state) -> bool:
        if key == Gdk.KEY_Tab and not state & Gdk.ModifierType.CONTROL_MASK and self.field.get_text():
            names = [self.store.get_item(i).name for i in range(min(MOST, self.store.get_n_items())) if self.store.get_item(i).name]
            self.field.set_text(complete(names, self.field.get_text()))
            self.field.set_position(-1)
            return True
        if key == Gdk.KEY_Escape and self.field.get_text():
            self.field.set_text("")
            return True
        return False

    def typed(self) -> None:
        self.asked += 1
        mine = self.asked
        GLib.timeout_add(50, lambda: mine == self.asked and self.draw() and False)
        text = self.field.get_text().strip()
        if len(text) > 2 and self.which in ("all", "new"):
            GLib.timeout_add(600, lambda: mine == self.asked and self.online(text, mine) and False)

    def online(self, text: str, mine: int) -> None:
        """The AUR keeps its descriptions on the server; they come a moment later."""
        self.waits(1)

        def work():
            found = self.book._json("search", text)

            def learn():
                self.waits(-1)
                for p in found:
                    if p["name"] not in self.everything or not self.everything[p["name"]][1]:
                        self.everything[p["name"]] = (p["from"], p["about"])
                if mine == self.asked:
                    self.draw(keep=True)
                return False
            GLib.idle_add(learn)
        threading.Thread(target=work, daemon=True).start()

    def enter(self) -> None:
        """Enter chooses the first one, like a click on it."""
        one = next((self.store.get_item(i) for i in range(self.store.get_n_items()) if self.store.get_item(i).name), None)
        if one and self.field.get_text().strip():
            self.toggle(one)

    # ---- what is shown ----------------------------------------------------------
    def view(self, which: str) -> None:
        self.which = which
        for key, pill in self.pills.items():
            (pill.add_css_class if key == which else pill.remove_css_class)("on")
        self.draw()

    def sorted_by(self, how: str) -> None:
        self.sort = how
        Shelf.keep("programs", sort=how)
        self.draw()

    def group(self) -> None:
        self.grouped = not self.grouped
        Shelf.keep("programs", group=self.grouped)
        (self.by.add_css_class if self.grouped else self.by.remove_css_class)("on")
        self.draw()

    def items(self) -> list[Item]:
        text = self.field.get_text().strip()
        if self.which == "updates":
            pool = {n: self.everything.get(n, ("", "")) for n in self.updates}
        elif self.which == "installed" or (self.which == "all" and not text):
            pool = {n: (self.everything.get(n, ("aur", ""))[0], p["about"]) for n, p in self.mine.items()}
        elif self.which == "new":
            pool = {n: v for n, v in self.everything.items() if n not in self.here}
        else:
            pool = self.everything
        names = suggest(pool, text, MOST if self.which in ("all", "new") else 1000) if text else [] if self.which == "new" else list(pool)
        found = []
        for n in names:
            mine, new = self.mine.get(n, {}), self.updates.get(n)
            found.append(Item(n, pool[n][0], pool[n][1] or mine.get("about", ""), n in self.here, mine.get("mb", 0.0), mine.get("date", 0),
                              f"{new['old']}  to  {new['new']}" + ("   restart after" if new["restart"] else "") if new else ""))
        order = {"name": lambda i: i.name, "size": lambda i: (-i.mb, i.name), "date": lambda i: (-i.date, i.name)}.get(self.sort)
        if order or not text:
            found.sort(key=order or (lambda i: i.name))
        if self.grouped:
            title = lambda i: "AUR" if i.place == "aur" else "Arch"
            found.sort(key=lambda i: title(i) != "Arch")
            with_heads, last = [], None
            for i in found:
                if title(i) != last:
                    last = title(i)
                    with_heads.append(Item(kind=f"{last}   {sum(title(j) == last for j in found)}"))
                with_heads.append(i)
            found = with_heads
        return found

    def draw(self, keep: bool = False) -> None:
        at = self.scroll.get_vadjustment().get_value()
        found = self.items()
        self.store.splice(0, self.store.get_n_items(), found)
        if not found:
            typed = self.field.get_text().strip()
            self.none.set_label("Looking…" if not self.loaded or (self.which == "updates" and self.busy) else
                                "Everything is up to date" if self.which == "updates" and not typed else
                                "Type a name, or what it should do" if not typed else "Nothing has that name")
        self.both.set_visible_child_name("list" if found else "none")
        if keep:
            GLib.idle_add(lambda: self.scroll.get_vadjustment().set_value(at) and False)
        elif found:
            self.list.scroll_to(0, Gtk.ListScrollFlags.NONE, None)
        self.tell()

    def setup(self, _f, slot) -> None:
        line = Gtk.Box(spacing=12, css_classes=["line"])
        line.tick = Gtk.CheckButton(valign=Gtk.Align.CENTER, can_target=False, can_focus=False)
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, valign=Gtk.Align.CENTER)
        line.name = Gtk.Label(xalign=0, css_classes=["name"], ellipsize=Pango.EllipsizeMode.END)
        line.about = Gtk.Label(xalign=0, css_classes=["hint"], ellipsize=Pango.EllipsizeMode.END)
        words.append(line.name)
        words.append(line.about)
        line.size = Gtk.Label(css_classes=["value"])
        line.place, line.state = Gtk.Label(css_classes=["chip"], valign=Gtk.Align.CENTER), Gtk.Label(label="Installed", css_classes=["chip", "here"], valign=Gtk.Align.CENTER)
        line.more = Gtk.Button(label="\U000f0493", css_classes=["reset", "quiet"], valign=Gtk.Align.CENTER, tooltip_text="What it opens, its notifications and rights")
        line.more.connect("clicked", lambda *_: self.window.program(package=slot.get_item().name))
        for part in (line.tick, words, line.size, line.place, line.state, line.more):
            line.append(part)
        line.kind = Gtk.Label(xalign=0, css_classes=["kind"])
        whole = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        whole.append(line.kind)
        whole.append(line)
        whole.line = line
        slot.set_child(whole)

    def bind(self, _f, slot) -> None:
        item, line = slot.get_item(), slot.get_child().line
        item.line = line
        line.kind.set_visible(bool(item.kind))
        line.set_visible(not item.kind)
        slot.set_activatable(not item.kind)
        line.kind.set_label(item.kind)
        line.name.set_label(item.name)
        line.about.set_label(item.update or item.about)
        line.about.set_visible(bool(item.update or item.about))
        line.size.set_label(f"{item.mb:.0f} MB" if item.mb >= 1 else "")
        line.place.set_label("AUR" if item.place == "aur" else "Arch")
        line.state.set_visible(item.here and self.which not in ("installed", "updates"))
        line.more.set_visible(item.here)
        line.tick.set_active(item.name in self.chosen)

    def unbind(self, _f, slot) -> None:
        slot.get_item().line = None

    # ---- several at once ----------------------------------------------------------
    def toggle(self, item: Item) -> None:
        if not item.name:
            return
        self.chosen ^= {item.name}
        if getattr(item, "line", None):
            item.line.tick.set_active(item.name in self.chosen)
        self.tell()

    def clear(self) -> None:
        self.chosen.clear()
        self.draw(keep=True)

    def tell(self) -> None:
        here = sorted(self.chosen & self.here)
        new = sorted(self.chosen - self.here)
        self.count.set_label(", ".join(here + new))
        self.remove_them.set_visible(bool(here))
        self.remove_them.set_label(f"Remove {len(here)}")
        self.install_them.set_visible(bool(new))
        self.install_them.set_label(f"Install {len(new)}")
        self.bar.set_reveal_child(bool(self.chosen))

    def work(self, what: str, here: bool) -> None:
        names = sorted(self.chosen & self.here if here else self.chosen - self.here)
        self.chosen -= set(names)
        self.draw(keep=True)
        self.book.job(what, *names)()
