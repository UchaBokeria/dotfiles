"""The page of every key combination: what is set, what is free, and a place to change both."""
from __future__ import annotations

from gi.repository import GLib, Gtk, Pango

from . import store
from .kit import confirm, glide
from .keymap import TABS, combos, told

SHOW = [("", "All"), ("set", "Set"), ("free", "Empty")]


class Keys(Gtk.Box):
    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12, css_classes=["page"], vexpand=True)
        self.window = window
        self.tab, self.show_what, self.adding = "set", "", ""

        top = Gtk.Box(spacing=12)
        top.append(Gtk.Label(label="Shortcuts", css_classes=["title"], xalign=0, hexpand=True))
        self.press = Gtk.Button(label="What does this key do?", css_classes=["push"], valign=Gtk.Align.CENTER, tooltip_text="Click, then press it")
        self.press.connect("clicked", lambda b: window.record(b, self.pressed))
        top.append(self.press)
        self.append(top)

        self.field = Gtk.Text(placeholder_text="A key, or what it does", css_classes=["search", "wide"])
        self.field.connect("changed", lambda *_: self.fill())
        self.append(self.field)

        self.line = Gtk.Box(spacing=10)
        self.tabs, self.shows = {}, {}
        pills = Gtk.Box(css_classes=["pills"], valign=Gtk.Align.CENTER)
        for key, title in TABS:
            pills.append(self.pill(self.tabs, key, title, self.view))
        roll = Gtk.ScrolledWindow(child=pills, vscrollbar_policy=Gtk.PolicyType.NEVER, hscrollbar_policy=Gtk.PolicyType.EXTERNAL,
                                  propagate_natural_width=True, halign=Gtk.Align.START)
        self.line.append(roll)
        self.filter = Gtk.Box(css_classes=["pills"], valign=Gtk.Align.CENTER, halign=Gtk.Align.START)
        for key, title in SHOW:
            self.filter.append(self.pill(self.shows, key, title, self.only))
        self.line.append(Gtk.Box(hexpand=True))
        self.line.append(self.filter)
        self.append(self.line)

        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.scroll = Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        glide(self.scroll)
        self.append(self.scroll)

    @staticmethod
    def pill(into: dict, key: str, title: str, act) -> Gtk.Button:
        into[key] = Gtk.Button(label=title, css_classes=["pill"], can_focus=False)
        into[key].connect("clicked", lambda *_: act(key))
        return into[key]

    def fit(self, narrow: bool) -> None:
        for pill in (*self.tabs.values(), *self.shows.values()):
            (pill.add_css_class if narrow else pill.remove_css_class)("tight")

    def load(self) -> None:
        self.fill()

    def view(self, tab: str) -> None:
        self.tab, self.adding = tab if tab in self.tabs else "set", ""
        self.fill(top=True)

    def only(self, what: str) -> None:
        self.show_what = what
        self.fill(top=True)

    def pressed(self, key: str) -> None:
        self.press.set_label("What does this key do?")
        self.field.set_text(key.lower())

    def change(self, work) -> None:
        self.adding = ""
        self.window.do(work, after=self.fill)

    # ---- the list

    def fill(self, top: bool = False) -> None:
        at = 0 if top else self.scroll.get_vadjustment().get_value()
        words = self.field.get_text().lower().split(" + ") if "+" in self.field.get_text() else self.field.get_text().lower().split()
        exact = store.plain(self.field.get_text()) if "+" in self.field.get_text() else ""
        while child := self.list.get_first_child():
            self.list.remove(child)
        for key, pill in self.tabs.items():
            (pill.add_css_class if key == self.tab and not words else pill.remove_css_class)("on")
        for key, pill in self.shows.items():
            (pill.add_css_class if key == self.show_what else pill.remove_css_class)("on")
        self.filter.set_visible(bool(words) or self.tab not in ("set", "own"))
        shown, lines = 0, []
        self.turn = turn = object()
        for group, entries in combos(None if words else self.tab):
            hits = [e for e in entries if (not self.show_what or (self.show_what == "set") == bool(e["name"]) or not self.filter.get_visible())
                    and (not words or exact == store.plain(e["key"])
                         or not exact and all(w.strip() in f"{e['key']} {e['shown']} {e['name']} {group}".lower() for w in words))]
            if not hits or shown > 150:
                continue
            if group:
                self.list.append(Gtk.Label(label=group, css_classes=["group"], xalign=0))
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"])
            for entry in hits[:150 - shown]:
                lines.append((card, entry))
                shown += 1
            self.list.append(card)
        if not shown:
            self.list.append(Gtk.Label(label="Nothing of that name" if words else "None yet. An empty one can be given a command in the other tabs",
                                       css_classes=["hint"], margin_top=30, wrap=True))
        def some(many: int) -> bool:
            if turn is not self.turn:
                return False                    # another list was asked for meanwhile
            for card, entry in lines[:many]:
                card.append(self.row(entry))
            del lines[:many]
            if not lines:
                GLib.idle_add(lambda: self.scroll.get_vadjustment().set_value(at) and False)
            return bool(lines)
        if some(14):
            GLib.timeout_add(12, some, 8)

    def row(self, e: dict) -> Gtk.Widget:
        line = Gtk.Box(spacing=10, css_classes=["row"])
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, valign=Gtk.Align.CENTER)
        words.append(Gtk.Label(label=e["name"] or "Empty", xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=[] if e["name"] else ["hint"]))
        if e.get("run"):
            words.append(Gtk.Label(label=e["run"], xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=["hint"]))
        line.append(words)

        def small(sign, tip, act):
            button = Gtk.Button(label=sign, css_classes=["reset"] + (["neg"] if tip.startswith(("Remove", "Switch")) else []), tooltip_text=tip, valign=Gtk.Align.CENTER)
            button.connect("clicked", lambda *_: act())
            line.append(button)
        kind, old = e["kind"], e.get("old", "")
        if kind == "rice" and e.get("moved"):
            small("\U000f054c", f"Back to {told(old)}", lambda: self.change(lambda: store.move_key(old, None)))
        cap = Gtk.Button(label=e["shown"] or "Off", css_classes=["keycap"] + ([] if e["name"] and e["key"] else ["off"]), valign=Gtk.Align.CENTER,
                         can_focus=False)
        line.append(cap)
        if kind == "rice":
            cap.set_tooltip_text("Click, then press the new keys")
            cap.connect("clicked", lambda b: self.window.record(b, lambda key: self.change(lambda: store.move_key(old, key))))
            if e["key"]:
                small("\U000f0156", "Switch this shortcut off", lambda: self.change(lambda: store.move_key(old, False)))
        elif kind == "own":
            def gone():
                self.change(lambda: store.own_keys(
                    [o for o in store.load().get("own", {}).get("list", []) if store.plain(o["key"]) != store.plain(e["key"])]))
            small("\U000f0156", "Remove", lambda: confirm(cap, f"Remove {e['name']}?", "Remove", gone))
        elif kind == "fixed":
            cap.set_sensitive(False)
        else:
            if self.adding == e["key"]:
                return self.form(e["key"], line)
            cap.set_tooltip_text("Give it something to do")
            cap.connect("clicked", lambda *_: self.add(e["key"]))
            small("\U000f0415", "Give it something to do", lambda: self.add(e["key"]))
        return line

    def add(self, key: str) -> None:
        self.adding = "" if self.adding == key else key
        self.fill()

    def form(self, key: str, line: Gtk.Box) -> Gtk.Widget:
        both = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        both.append(line)
        fields = Gtk.Box(spacing=8, css_classes=["row"])
        name = Gtk.Text(css_classes=["field"], placeholder_text="Name", width_chars=12)
        what = Gtk.Text(css_classes=["field"], placeholder_text="Command", hexpand=True)

        def save(*_):
            if not name.get_text().strip() or not what.get_text().strip():
                self.window.done(False, "Give it a name and a command first")
                return
            one = {"key": key, "run": what.get_text().strip(), "name": name.get_text().strip()}
            self.change(lambda: store.own_keys(store.load().get("own", {}).get("list", []) + [one]))
        what.connect("activate", save)
        good = Gtk.Button(label="Add", css_classes=["push", "go"])
        good.connect("clicked", save)
        for part in (name, what, good):
            fields.append(part)
        both.append(fields)
        GLib.idle_add(lambda: name.grab_focus() and False)
        return both
