"""The window: a sidebar of pages, cards of rows, and a search across all."""
from __future__ import annotations

import os
import sys
import threading

os.environ.setdefault("GSK_RENDERER", "gl")     # Vulkan would wake a sleeping NVIDIA card

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from blackwall_theme.palette import load as palette  # noqa: E402
from blackwall_theme.tokens import build as tokens  # noqa: E402

from . import pages as P  # noqa: E402
from . import store  # noqa: E402

APP = "dev.blackwall.settings"
WAIT = 140          # ms a slider rests before its value is applied


def css(t) -> str:
    move = "cubic-bezier(0.32, 0.72, 0, 1)"
    return f"""
* {{ outline: none; }}
window {{ background: linear-gradient(158deg, {t.bg.alpha(38).css}, {t.bg.alpha(54).css}); color: {t.fg.css};
          font-family: {t.font_ui}; font-size: 13px;
          box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 1px 0 {t.rim_top.css}; }}
.side {{ background: {t.sunken.css}; padding: 18px 12px; min-width: 212px; box-shadow: inset -1px 0 0 {t.edge.css}; }}
.brand {{ font-size: 15px; font-weight: 700; margin: 2px 10px 12px 10px; }}
.search {{ background: {t.sunken_deep.css}; border: none; border-radius: 999px; padding: 4px 12px; min-height: 28px;
           color: {t.fg.css}; box-shadow: inset 0 0 0 1px {t.edge.css}; margin-bottom: 10px; }}
.search:focus-within {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.tab {{ background: transparent; border: none; box-shadow: none; border-radius: {t.r_md}; padding: 8px 10px; color: {t.muted.css};
        font-weight: 500; transition: background 200ms {move}, color 200ms; }}
.tab:hover {{ background: {t.hover.css}; color: {t.fg.css}; }}
.tab.on {{ background: {t.accent_lo.css}; color: {t.fg.css}; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.icon {{ font-family: {t.font_icon}; font-size: 16px; }}
.tab.on .icon {{ color: {t.accent.css}; }}
.page {{ padding: 26px 30px 30px 30px; }}
.title {{ font-size: 24px; font-weight: 700; margin-bottom: 6px; }}
.group {{ font-size: 11px; font-weight: 600; color: {t.muted.css}; margin: 16px 4px 7px 4px; }}
.card {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: {t.r_lg};
         box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.row {{ padding: 11px 16px; min-height: 32px; }}
.row + .row {{ box-shadow: inset 0 1px 0 {t.edge.css}; }}
.name {{ font-weight: 500; }}
.hint {{ font-size: 11px; color: {t.muted.css}; }}
.value {{ color: {t.muted.css}; font-size: 12px; font-feature-settings: "tnum"; }}
switch {{ background: {t.sunken_deep.css}; border: none; border-radius: 999px; min-width: 42px; min-height: 22px;
          box-shadow: inset 0 0 0 1px {t.edge.css}; transition: background 220ms {move}; }}
switch:checked {{ background: {t.accent.css}; }}
switch slider {{ background: {t.fg.css}; border: none; box-shadow: none; border-radius: 999px; min-width: 18px;
                 min-height: 18px; margin: 2px; }}
switch image {{ color: transparent; }}
scale {{ min-width: 190px; padding: 0; }}
scale trough {{ background: {t.sunken_deep.css}; border: none; border-radius: 999px; min-height: 6px; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
scale highlight {{ background: {t.accent.css}; border: none; border-radius: 999px; min-height: 6px; min-width: 2px; }}
scale slider {{ background: {t.fg.css}; border: none; border-radius: 999px; min-width: 18px; min-height: 18px;
                margin: -6px 0; box-shadow: 0 1px 4px rgba(0,0,0,0.4); }}
.pills {{ background: {t.sunken_deep.css}; border-radius: 999px; padding: 3px; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.pill {{ background: transparent; border: none; box-shadow: none; border-radius: 999px; padding: 4px 14px; min-height: 22px;
         color: {t.muted.css}; font-weight: 500; transition: background 200ms {move}, color 200ms; }}
.pill:hover {{ color: {t.fg.css}; }}
.pill.on {{ background: {t.accent.css}; color: {t.on_accent.css}; }}
.push, dropdown > button {{ background: {t.raised_hi.css}; color: {t.fg.css}; border: none; border-radius: 999px; padding: 4px 16px;
         min-height: 26px; font-weight: 500; box-shadow: inset 0 0 0 1px {t.rim.css}; }}
.push:hover, dropdown > button:hover {{ background: {t.hover.css}; }}
popover > contents {{ background: {t.bg.css}; color: {t.fg.css}; border: none; border-radius: {t.r_lg}; padding: 6px;
         box-shadow: inset 0 0 0 1px {t.rim.css}; }}
popover listview {{ background: transparent; }}
popover row {{ border-radius: {t.r_md}; padding: 6px 10px; }}
popover row:hover, popover row:selected {{ background: {t.accent_lo.css}; }}
.field {{ background: {t.sunken_deep.css}; color: {t.fg.css}; border: none; border-radius: {t.r_md}; min-height: 28px; padding: 2px 10px;
          box-shadow: inset 0 0 0 1px {t.edge.css}; font-family: {t.font_mono}; font-size: 12px; }}
.field:focus-within {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.reset {{ font-family: {t.font_icon}; background: transparent; border: none; box-shadow: none; color: {t.accent.css}; padding: 0;
          min-width: 26px; min-height: 26px; border-radius: 999px; }}
.reset:hover {{ background: {t.accent_lo.css}; }}
.toast {{ background: {t.bg.css}; color: {t.fg.css}; border-radius: 999px; padding: 9px 20px; margin: 18px;
          box-shadow: inset 0 0 0 1px {t.bad_edge.css}; }}
scrollbar {{ background: transparent; border: none; }}
scrollbar slider {{ background: {t.edge.css}; border: none; border-radius: 999px; min-width: 5px; }}
tooltip {{ background: {t.bg.css}; color: {t.fg.css}; border-radius: {t.r_md}; }}
"""


def label(text: str, *classes, **more) -> Gtk.Label:
    return Gtk.Label(label=text, css_classes=list(classes), xalign=0, **more)


class Window(Gtk.ApplicationWindow):
    def __init__(self, app, first: str):
        super().__init__(application=app, title="Settings", default_width=1000, default_height=700, decorated=False)
        self.facts: dict = {}
        self.loading = False
        self.pages = P.build(laptop=bool(os.environ.get("BW_LAPTOP")) or any(os.path.exists(f"/sys/class/power_supply/BAT{n}") for n in (0, 1)))
        self.tabs: dict[str, Gtk.Button] = {}

        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, css_classes=["side"])
        side.append(label("Settings", "brand"))
        self.search = Gtk.Text(placeholder_text="Search", css_classes=["search"])
        self.search.connect("changed", lambda *_: self.find(self.search.get_text()))
        side.append(self.search)
        for page in self.pages:
            line = Gtk.Box(spacing=11)
            line.append(Gtk.Label(label=page.icon, css_classes=["icon"], width_chars=2))
            line.append(label(page.title))
            tab = Gtk.Button(child=line, css_classes=["tab"])
            tab.connect("clicked", lambda _b, k=page.key: self.open(k))
            self.tabs[page.key] = tab
            side.append(tab)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=160,
                               hexpand=True, vexpand=True)
        self.toast = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_UP, valign=Gtk.Align.END,
                                  halign=Gtk.Align.CENTER, can_target=False)
        self.said = Gtk.Label(css_classes=["toast"], ellipsize=Pango.EllipsizeMode.END, max_width_chars=70)
        self.toast.set_child(self.said)
        over = Gtk.Overlay(child=self.stack)
        over.add_overlay(self.toast)
        body = Gtk.Box()
        body.append(side)
        body.append(over)
        self.set_child(body)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.open(first if first in self.tabs else self.pages[0].key)

    # ---- moving around ---------------------------------------------------
    def key(self, _c, key, _code, state):
        control = state & Gdk.ModifierType.CONTROL_MASK
        if key == Gdk.KEY_Escape:
            if self.search.get_text():
                self.search.set_text("")
            else:
                self.close()
            return True
        if control and key in (Gdk.KEY_f, Gdk.KEY_k):
            self.search.grab_focus()
            return True
        if control and key in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Page_Down, Gdk.KEY_Page_Up):
            names = [p.key for p in self.pages]
            back = key in (Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Page_Up)
            self.open(names[(names.index(self.now) + (-1 if back else 1)) % len(names)])
            return True
        return False

    def open(self, key: str) -> None:
        self.now = key
        for name, tab in self.tabs.items():
            (tab.add_css_class if name == key else tab.remove_css_class)("on")
        self.ask(lambda: self.show(next(p for p in self.pages if p.key == key)))

    def ask(self, then) -> None:
        """Read the state of the machine off the main loop, then draw."""
        def work():
            facts = P.facts()
            GLib.idle_add(lambda: (setattr(self, "facts", facts), then()) and False)
        if self.facts:
            then()
        threading.Thread(target=work, daemon=True).start()

    def show(self, page: P.Page) -> None:
        if self.now != page.key or self.search.get_text():
            return
        self.put(page.title, page.groups or P.everything(self.facts["hypr"]), page.key)

    def find(self, text: str) -> None:
        words = text.lower().split()
        if not words:
            self.open(self.now)
            return
        hits, seen = [], set()
        sources = [(f"{p.title}" + (f" · {g}" if g else ""), rows) for p in self.pages for g, rows in p.groups]
        for name, rows in sources + P.everything(self.facts.get("hypr", {})):
            found = [r for r in rows if (not r.opt or r.opt not in seen)
                     and all(w in f"{name} {r.title} {r.hint} {r.words}".lower() for w in words)]
            seen.update(r.opt for r in found if r.opt)
            if found:
                hits.append((name, found[:25]))
        self.put("Search" if hits else "Nothing found", hits[:12], "search")

    def put(self, title: str, groups, key: str) -> None:
        old = self.stack.get_visible_child()
        at = old.get_vadjustment().get_value() if old and getattr(old, "key", None) == key else 0
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["page"])
        page.append(label(title, "title"))
        self.loading = True
        for name, rows in groups:
            if name:
                page.append(label(name, "group"))
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"])
            for row in rows:
                card.append(self.row(row))
            page.append(card)
        self.loading = False
        scroll = Gtk.ScrolledWindow(child=page, hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.key = key
        self.stack.add_child(scroll)
        if at:
            self.stack.set_transition_duration(0)
        self.stack.set_visible_child(scroll)
        self.stack.set_transition_duration(160)
        if at:
            GLib.idle_add(lambda: scroll.get_vadjustment().set_value(at) and False)
        if old:
            GLib.timeout_add(220, lambda: self.stack.remove(old) and False)

    # ---- rows ------------------------------------------------------------
    def value(self, row: P.Row):
        if row.opt:
            d = self.facts["hypr"].get(row.opt) or self.facts["hypr"].get(row.opt.replace(":", ".")) or {}
            now = d.get("current", d.get("default"))
            parts = str(now).split()
            return int(parts[0]) if row.kind == "slider" and len(parts) == 4 and len(set(parts)) == 1 else now
        try:
            return row.get(self.facts) if row.get else None
        except (KeyError, TypeError, AttributeError):
            return None

    def row(self, row: P.Row) -> Gtk.Widget:
        line = Gtk.Box(spacing=16, css_classes=["row"])
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, valign=Gtk.Align.CENTER)
        words.append(label(row.title, "name", wrap=True))
        if row.hint:
            words.append(label(row.hint, "hint", wrap=True, max_width_chars=60))
        line.append(words)
        if row.opt and row.opt in self.facts["chosen"]:
            reset = Gtk.Button(label="\U000f054c", css_classes=["reset"], valign=Gtk.Align.CENTER,
                               tooltip_text="Back to the rice's own value")
            reset.connect("clicked", lambda *_: self.do(lambda: store.reset_option(row.opt)))
            line.append(reset)
        control = getattr(self, "make_" + row.kind)(row, self.value(row))
        control.set_valign(Gtk.Align.CENTER)
        line.append(control)
        return line

    def change(self, row: P.Row, value) -> None:
        if self.loading:
            return
        self.do((lambda: store.set_option(row.opt, value)) if row.opt else (lambda: row.set(value)))

    def do(self, work) -> None:
        def go():
            try:
                ok, said = work() or (True, "")
            except Exception as problem:            # noqa: BLE001 - shown to the owner
                ok, said = False, str(problem)
            GLib.idle_add(lambda: self.done(ok, said) and False)
        threading.Thread(target=go, daemon=True).start()

    def done(self, ok: bool, said: str) -> None:
        if not ok:
            self.said.set_label((said or "That did not work").splitlines()[0])
            self.toast.set_reveal_child(True)
            GLib.timeout_add(4200, lambda: self.toast.set_reveal_child(False) and False)
        self.ask_again()

    def ask_again(self) -> None:
        def work():
            facts = P.facts()

            def draw():
                self.facts = facts
                if self.search.get_text():
                    self.find(self.search.get_text())
                else:
                    self.show(next(p for p in self.pages if p.key == self.now))
                return False
            GLib.idle_add(draw)
        threading.Thread(target=work, daemon=True).start()

    def make_switch(self, row, value):
        control = Gtk.Switch(active=bool(value))
        control.connect("notify::active", lambda s, _p: self.change(row, s.get_active()))
        return control

    def make_slider(self, row, value):
        box = Gtk.Box(spacing=12)
        try:
            value = float(value)
        except (TypeError, ValueError):
            value = row.lo
        whole = float(row.step).is_integer()
        shown = Gtk.Label(css_classes=["value"], xalign=1, width_chars=7)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, min(row.lo, value), max(row.hi, value), row.step)
        scale.set_draw_value(False)
        wait = [0]

        def text():
            now = scale.get_value()
            shown.set_label(f"{now:.0f}{row.unit}" if whole else f"{now:.2f}".rstrip("0").rstrip(".") + row.unit)

        def settle():
            wait[0] = 0
            now = scale.get_value()
            self.change(row, int(round(now)) if whole else round(now, 3))
            return False

        def moved(*_):
            text()
            if self.loading:
                return
            if wait[0]:
                GLib.source_remove(wait[0])
            wait[0] = GLib.timeout_add(WAIT, settle)
        scale.set_value(value)
        scale.connect("value-changed", moved)
        # The wheel scrolls the page; it must not change what it passes over.
        wheel = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL,
                                          propagation_phase=Gtk.PropagationPhase.CAPTURE)

        def roll(_c, _dx, dy):
            place = scale.get_ancestor(Gtk.ScrolledWindow).get_vadjustment()
            place.set_value(place.get_value() + dy * 60)
            return True
        wheel.connect("scroll", roll)
        scale.add_controller(wheel)
        text()
        box.append(scale)
        box.append(shown)
        return box

    def make_choice(self, row, value):
        box = Gtk.Box(spacing=2, css_classes=["pills"])
        for one, name in row.options:
            pill = Gtk.Button(label=name, css_classes=["pill"] + (["on"] if str(one) == str(value) else []))

            def pick(button, one=one):
                child = box.get_first_child()
                while child:
                    (child.add_css_class if child is button else child.remove_css_class)("on")
                    child = child.get_next_sibling()
                self.change(row, one)
            pill.connect("clicked", pick)
            box.append(pill)
        return box

    def make_list(self, row, value):
        options = list(row.options(self.facts) if callable(row.options) else row.options)
        at = next((i for i, (one, _n) in enumerate(options) if str(one) == str(value)), None)
        if at is None:
            options.insert(0, (value, str(value) if value not in (None, "") else "Not set"))
            at = 0
        control = Gtk.DropDown.new_from_strings([str(n)[:46] for _one, n in options])
        control.set_selected(at)
        control.connect("notify::selected", lambda d, _p: self.change(row, options[d.get_selected()][0]))
        return control

    def make_text(self, row, value):
        control = Gtk.Text(css_classes=["field"], width_chars=22)
        control.set_text("" if value is None else str(value))
        control.connect("activate", lambda e: self.change(row, e.get_text()))
        control.set_tooltip_text("Enter applies it")
        return control

    def make_button(self, row, _value):
        control = Gtk.Button(label=row.options or "Open", css_classes=["push"])
        control.connect("clicked", lambda *_: self.change(row, None))
        return control

    def make_info(self, _row, value):
        return Gtk.Label(label="" if value is None else str(value), css_classes=["value"])


def main() -> int:
    first = sys.argv[1] if len(sys.argv) > 1 else ""
    if first in ("-h", "--help"):
        print("blackwall-settings [PAGE]    the Settings app; PAGE is look, windows, input, power, all ...")
        return 0
    app = Gtk.Application(application_id=APP, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def start(app):
        if window := app.get_active_window():
            window.present()
            return
        provider = Gtk.CssProvider()
        provider.load_from_string(css(tokens(palette())))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_USER)
        Window(app, first).present()
    app.connect("activate", start)
    return app.run([])
