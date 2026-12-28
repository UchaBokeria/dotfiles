"""The window: a sidebar of pages, cards of rows, and a search across all."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

os.environ.setdefault("GSK_RENDERER", "gl")     # Vulkan would wake a sleeping NVIDIA card

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from blackwall_theme.live import follow  # noqa: E402
from blackwall_theme.palette import load as palette  # noqa: E402
from blackwall_theme.tokens import build as tokens  # noqa: E402

from . import pages as P  # noqa: E402
from .kit import confirm, glide, menu_css, strip, tone  # noqa: E402
from . import colours, programs, sensors, store  # noqa: E402

APP = "dev.blackwall.settings"
PANELS = Path(__file__).resolve().parents[2] / "scripts/blackwall-panels"
# Too long to draw at once: one tab at a time. The number is how many groups at the
# top are always there.
PARTED = {"all": 0, "notify": 2}
WAIT = 140          # ms a slider rests before its value is applied


def css(t) -> str:
    move = "cubic-bezier(0.32, 0.72, 0, 1)"
    return f"""
* {{ outline: none; }}
window {{ background: linear-gradient(158deg, {t.bg.alpha(38).css}, {t.bg.alpha(54).css}); color: {t.fg.css};
          font-family: {t.font_ui}; font-size: {t.size(14)};
          box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 1px 0 {t.rim_top.css}; }}
.side {{ padding: 18px 12px; min-width: 212px; }}
.aside {{ background: {t.sunken.css}; box-shadow: inset -1px 0 0 {t.edge.css}; }}
.narrow .side {{ min-width: 0; padding: 18px 8px; }}
.narrow .page, .narrow .programs {{ padding: 20px 16px; }}
.search.wide {{ padding: 6px 16px; margin-bottom: 0; font-size: {t.size(15)}; }}
.narrow scale {{ min-width: 110px; }}
.brand {{ font-size: {t.size(16)}; font-weight: 700; margin: 2px 10px 12px 10px; }}
.search {{ background: {t.sunken_deep.css}; border: none; border-radius: 999px; padding: 4px 12px; min-height: 28px;
           color: {t.fg.css}; box-shadow: inset 0 0 0 1px {t.edge.css}; margin-bottom: 10px; }}
.search:focus-within {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.tab {{ background: transparent; border: none; box-shadow: none; border-radius: {t.r_md}; padding: 8px 10px; color: {t.muted.css};
        font-weight: 500; transition: background 200ms {move}, color 200ms; }}
.tab:hover {{ background: {t.hover.css}; color: {t.fg.css}; }}
.tab.on {{ background: {t.accent_lo.css}; color: {t.fg.css}; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.icon {{ font-family: {t.font_icon}; font-size: {t.size(17)}; }}
.tab.on .icon {{ color: {t.accent.css}; }}
.page {{ padding: 26px 30px 30px 30px; }}
.title {{ font-size: {t.size(24)}; font-weight: 700; margin-bottom: 6px; }}
.group {{ font-size: {t.size(12)}; font-weight: 600; color: {t.muted.css}; margin: 16px 4px 7px 4px; }}
.card {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: {t.r_lg};
         box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.card {{ transition: box-shadow 420ms; }}
.card.here {{ box-shadow: inset 0 0 0 2px {t.accent.css}; }}
.row {{ padding: 11px 16px; min-height: 32px; }}
switch:disabled, scale:disabled, .pills:disabled, dropdown:disabled {{ opacity: 0.35; }}
.row + .row {{ box-shadow: inset 0 1px 0 {t.edge.css}; }}
.name {{ font-weight: 500; }}
.hint {{ font-size: {t.size(12)}; color: {t.muted.css}; }}
.value {{ color: {t.muted.css}; font-size: {t.size(13)}; font-feature-settings: "tnum"; }}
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
.pills {{ background: {t.sunken_deep.css}; border-radius: 999px; padding: 5px 6px; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.pill {{ background: transparent; border: none; box-shadow: none; border-radius: 999px; padding: 4px 14px; min-height: 22px;
         color: {t.muted.css}; font-weight: 500; transition: background 200ms {move}, color 200ms; }}
.pill.tight {{ padding: 4px 8px; font-size: {t.size(12)}; }}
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
          box-shadow: inset 0 0 0 1px {t.edge.css}; font-family: {t.font_mono}; font-size: {t.size(13)}; }}
.field:focus-within {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.reset {{ font-family: {t.font_icon}; background: transparent; border: none; box-shadow: none; color: {t.accent.css}; padding: 0;
          min-width: 26px; min-height: 26px; border-radius: 999px; }}
.reset.back {{ min-width: 34px; min-height: 34px; background: {t.raised_hi.css}; color: {t.fg.css}; }}
.reset.quiet {{ color: {t.faint.css}; }}
.keycap {{ background: {t.sunken_deep.css}; color: {t.fg.css}; border: none; border-radius: {t.r_sm}; padding: 3px 12px; min-height: 26px;
           font-family: {t.font_mono}; font-size: {t.size(13)}; box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 -2px 0 {t.edge.css};
           transition: background 200ms {move}; }}
.keycap:hover {{ background: {t.hover.css}; }}
.keycap.on {{ background: {t.accent.css}; color: {t.on_accent.css}; }}
.keycap.off {{ color: {t.faint.css}; }}
.ask {{ background: {t.bg.css}; border-radius: 999px; padding: 8px 10px 8px 20px; margin: 18px; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.push.go {{ background: {t.accent.css}; color: {t.on_accent.css}; box-shadow: none; }}
.push.pos {{ background: {t.accent_lo.css}; color: {t.accent.css}; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.push.pos:hover {{ background: {t.accent_hi.css}; }}
.push.neg {{ background: {t.neg_lo.css}; color: {t.neg.css}; box-shadow: inset 0 0 0 1px {t.neg_edge.css}; }}
.push.neg:hover {{ background: {t.neg_edge.css}; }}
.push:disabled {{ opacity: 0.4; }}
.reset.neg {{ color: {t.neg.css}; }}
.reset.neg:hover {{ background: {t.neg_lo.css}; }}
.search.here {{ min-width: 170px; margin: 0; }}
.pills.parts {{ margin: 12px 0 2px 0; }}
.pills.wrap {{ border-radius: 22px; padding: 6px 7px; }}
.reset:hover {{ background: {t.accent_lo.css}; }}
.toast {{ background: {t.bg.css}; color: {t.fg.css}; border-radius: 999px; padding: 9px 20px; margin: 18px;
          box-shadow: inset 0 0 0 1px {t.bad_edge.css}; }}
.tiles {{ padding: 8px; }}
.tile {{ background: {t.sunken.css}; border-radius: {t.r_md}; padding: 12px 14px; }}
.number {{ font-size: {t.size(22)}; font-weight: 700; font-feature-settings: "tnum"; }}
.tile.warn .number {{ color: {t.warn.css}; }}
.tile.bad .number {{ color: {t.bad.css}; }}
progressbar trough {{ min-width: 20px; background: {t.sunken_deep.css}; border: none; border-radius: 999px; min-height: 5px; }}
progressbar progress {{ min-width: 2px; background: {t.accent.css}; border: none; border-radius: 999px; min-height: 5px; }}
.tile.good progress {{ background: {t.good.css}; }}
.tile.warn progress {{ background: {t.warn.css}; }}
.tile.bad progress {{ background: {t.bad.css}; }}
{menu_css(t)}
scrollbar {{ background: transparent; border: none; }}
scrollbar slider {{ background: {t.edge.css}; border: none; border-radius: 999px; min-width: 5px; }}
tooltip {{ background: {t.bg.css}; color: {t.fg.css}; border-radius: {t.r_md}; }}
""" + programs.css(t) + sensors.css(t) + colours.css(t)


def label(text: str, *classes, **more) -> Gtk.Label:
    return Gtk.Label(label=text, css_classes=list(classes), xalign=0, **more)


ART = Path(__file__).resolve().parents[1] / "icons/hicolor/scalable/apps"


def known(what: str):
    """A program by its .desktop name, without reading every program there is."""
    try:
        return Gio.DesktopAppInfo.new(what)
    except TypeError:
        return None


def picture(what: str) -> Gtk.Image:
    """A file, one of the rice's own pictures, or the icon of a program."""
    own = ART / f"{what}.svg"
    if what.startswith("/") or own.exists():
        return Gtk.Image(file=what if what.startswith("/") else str(own), pixel_size=30, valign=Gtk.Align.CENTER)
    icon = None
    if what.endswith(".desktop"):
        sys.path.append(str(store.SCRIPTS))
        from blackwall_glyphs import picture_for
        if found := picture_for(what):
            return Gtk.Image(file=found, pixel_size=30, valign=Gtk.Align.CENTER)
        app = known(what)
        icon = app.get_icon() if app else None
    return Gtk.Image(gicon=icon or Gio.ThemedIcon.new("application-x-executable"), pixel_size=30, valign=Gtk.Align.CENTER)


class Window(Gtk.ApplicationWindow):
    def __init__(self, app, first: str, book=P):
        self.book = book            # the module with the pages: pages.py or system.py
        name = getattr(book, "TITLE", "Settings")
        super().__init__(application=app, title=name, default_width=1000, default_height=700, decorated=False)
        self.facts: dict = self.remembered()
        self.fresh: set[str] = set()        # what was asked in this window, not remembered
        self.tokens = tokens(palette())
        self.loading = False
        self.field: Gtk.Text | None = None
        self.pages = book.build(laptop=bool(os.environ.get("BW_LAPTOP")) or any(os.path.exists(f"/sys/class/power_supply/BAT{n}") for n in (0, 1)))
        self.tabs: dict[str, Gtk.Button] = {}
        self.wholes: dict[str, Gtk.Widget] = {}     # pages that draw themselves stay as they were left

        self.marks: list[tuple] = []        # of every tab: plain sign, coloured picture, name
        self.narrow = False
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, css_classes=["side"])
        self.brand = label(name, "brand")
        side.append(self.brand)
        self.search = Gtk.Text(placeholder_text="Search", css_classes=["search"])
        self.search.connect("changed", lambda *_: self.find(self.search.get_text()))
        side.append(self.search)
        for page in self.pages:
            line = Gtk.Box(spacing=11)
            sign = Gtk.Label(label=page.icon, css_classes=["icon"], width_chars=2)
            art = Gtk.Image(file=str(ART / f"blackwall-{book.PICTURES.get(page.key, 'services')}.svg"), pixel_size=24)
            words = label(page.title)
            for part in (sign, art, words):
                line.append(part)
            self.marks.append((sign, art, words))
            tab = Gtk.Button(child=line, css_classes=["tab"], tooltip_text=page.title)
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
        self.over = over
        body = Gtk.Box()
        # Tabs scroll when the window is low, and lose their names when it is narrow.
        body.append(Gtk.ScrolledWindow(child=side, hscrollbar_policy=Gtk.PolicyType.NEVER, css_classes=["aside"]))
        body.append(over)
        self.connect("realize", lambda *_: self.get_surface().connect("layout", lambda _s, wide, _h: self.fit(wide)))
        self.dress()
        self.set_child(body)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        if getattr(book, "REFRESH", False):
            self.connect("notify::is-active", lambda *_: self.is_active() and self.facts and self.ask_again())
        if getattr(book, "ENTER", False):
            self.search.connect("activate", lambda *_: self.first())
        self.drawn = None                   # what the page on the screen says, to leave it alone while that holds
        self.typed: dict[str, str] = {}     # what is searched on each page
        self.part = {}                      # the open tab of each page in PARTED
        # A program that was just installed appears without opening the page again.
        self.programs = Gio.AppInfoMonitor.get()
        self.programs.connect("changed", lambda *_: self.now in ("notify", "apps") and self.ask_again())
        self.goal = ""                      # a card to show, from PAGE:CARD
        self.deep = None                    # the page of one program: its name and what reads it
        self.go_to(first)

    def dress(self) -> None:
        art = P.pictures()
        for sign, picture, words in self.marks:
            sign.set_visible(not art)
            picture.set_visible(art)
            words.set_visible(not self.narrow)

    def fit(self, wide: int) -> None:
        """Half a screen, or less: everything stays within reach."""
        if (wide < 760) == self.narrow:
            return
        self.narrow = wide < 760
        self.brand.set_visible(not self.narrow)
        self.search.set_visible(not self.narrow)
        (self.add_css_class if self.narrow else self.remove_css_class)("narrow")
        self.dress()
        for page in self.wholes.values():
            page.fit(self.narrow)

    def go_to(self, place: str) -> None:
        """PAGE, or PAGE:CARD with the title of a card on it."""
        page, _, self.goal = place.partition(":")
        self.search.set_text("")
        self.open(page if page in self.tabs or page in getattr(self.book, "ALIAS", {}) else self.pages[0].key)
        # A slow answer may draw the page again; after this it is the owner's.
        GLib.timeout_add(2500, lambda: setattr(self, "goal", "") and False)

    def reveal(self, scroll, heads: dict) -> None:
        """Scroll to the card that was asked for and light it up for a moment."""
        found = next((w for name, w in heads.items() if name.lower().startswith(self.goal.lower())), None) if self.goal else None
        if not found:
            return
        head, card = found

        def move() -> bool:
            ok, box = head.compute_bounds(scroll.get_child().get_child() if isinstance(scroll.get_child(), Gtk.Viewport) else scroll.get_child())
            if ok:
                scroll.get_vadjustment().set_value(max(0, box.get_y() - 24))
            card.add_css_class("here")
            GLib.timeout_add(1600, lambda: card.remove_css_class("here") and False)
            return False
        GLib.timeout_add(60, move)

    def first(self) -> None:
        """Press the first button of what the search found."""
        def look(widget):
            if isinstance(widget, Gtk.Button):
                return widget
            child = widget.get_first_child()
            while child:
                if hit := look(child):
                    return hit
                child = child.get_next_sibling()
        shown = self.stack.get_visible_child()
        if self.search.get_text() and shown and (button := look(shown)):
            button.emit("clicked")

    # ---- moving around ---------------------------------------------------
    def key(self, _c, key, _code, state):
        control = state & Gdk.ModifierType.CONTROL_MASK
        if key == Gdk.KEY_Escape:
            if self.search.get_text():
                self.search.set_text("")
            elif self.deep:
                self.open(self.now)
            else:
                self.close()
            return True
        if control and key in (Gdk.KEY_f, Gdk.KEY_k):
            self.search.set_visible(True)
            self.search.grab_focus()
            return True
        if control and key in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Page_Down, Gdk.KEY_Page_Up):
            names = [p.key for p in self.pages]
            back = key in (Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Page_Up)
            self.open(names[(names.index(self.now) + (-1 if back else 1)) % len(names)])
            return True
        return False

    def program(self, app: str = "", name: str = "", package: str = "") -> None:
        """The page of one program, over the page it was opened from."""
        from . import onepage
        self.deep_picture = app or onepage.app_of(package)
        self.deep = (name or package, lambda: onepage.groups(onepage.read(app, package)))
        self.put(self.deep[0], [("", [P.Row("info", "Looking…", get=lambda f: "")])], "deep")
        self.look_deep()

    def look_deep(self) -> None:
        deep = self.deep

        def work():
            try:
                groups = deep[1]()
            except Exception as problem:            # noqa: BLE001 - shown to the owner
                groups = [("", [P.Row("info", "Not readable", str(problem), get=lambda f: "")])]
            GLib.idle_add(lambda: self.deep is deep and self.put(deep[0], groups, "deep") and False)
        threading.Thread(target=work, daemon=True).start()

    def open(self, key: str) -> None:
        self.deep = self.drawn = None
        key, view = getattr(self.book, "ALIAS", {}).get(key, (key, ""))
        self.now = key
        for name, tab in self.tabs.items():
            (tab.add_css_class if name == key else tab.remove_css_class)("on")
        page = next(p for p in self.pages if p.key == key)
        if page.whole:
            self.whole(page, view)
        else:
            self.ask(lambda: self.show(page))

    def stays(self, shown) -> bool:
        return any(w.frame is shown for w in self.wholes.values())

    def whole(self, page: P.Page, view: str = "") -> None:
        """A page with a life of its own: it is made once and never drawn again from here."""
        old = self.stack.get_visible_child()        # before adding: the first child becomes the visible one
        widget = self.wholes.get(page.key)
        if not widget:
            widget = self.wholes[page.key] = page.whole(self)
            widget.fit(self.narrow)
            # Its own scroller lets the window get narrower than the page wants to be.
            widget.frame = Gtk.ScrolledWindow(child=widget, vscrollbar_policy=Gtk.PolicyType.NEVER)
            self.stack.add_child(widget.frame)
        self.stack.set_visible_child(widget.frame)
        if old and old is not widget.frame and not self.stays(old):
            GLib.timeout_add(220, lambda: self.stack.remove(old) and False)
        if old is not widget.frame:
            widget.load()
        if view:
            widget.view(view)
        widget.field.grab_focus()

    def ask(self, then) -> None:
        """Draw what is known, ask the machine off the main loop, draw again.

        The page's own questions and the common ones go out side by side: one
        slow answer, a VPN for example, must not hold back the rest."""
        def work(asks):
            facts = self.book.facts(asks)
            GLib.idle_add(lambda: (self.learn(facts), then()) and False)
        if self.facts:
            then()
        for asks in (self.book.COMMON, self.book.ONLY.get(self.now, {})):
            if asks:
                threading.Thread(target=work, args=(asks,), daemon=True).start()

    # The last answers, so the next window has something to show at once.
    def memory(self) -> Path:
        return Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "blackwall" / f"window-{self.get_title().lower()}.json"

    def remembered(self) -> dict:
        try:
            found = json.loads(self.memory().read_text())
            return found if isinstance(found, dict) else {}
        except (OSError, ValueError):
            return {}

    def learn(self, facts: dict) -> None:
        self.facts.update(facts)
        self.fresh.update(facts)
        try:
            path = self.memory()
            path.parent.mkdir(mode=0o700, exist_ok=True)
            fresh = path.with_suffix(".new")
            fresh.touch(mode=0o600)
            fresh.write_text(json.dumps(self.facts))
            fresh.replace(path)
        except (OSError, TypeError, ValueError):
            pass

    def show(self, page: P.Page) -> None:
        if self.now != page.key or self.search.get_text() or page.whole or self.deep:
            return
        groups = self.book.everything(self.facts.get("hypr", {})) if page.key == "all" else page.groups + (page.more(self.facts) if page.more else [])
        says = page.key, self.told(groups)
        shown = self.stack.get_visible_child()
        if says == self.drawn and getattr(shown, "key", None) == page.key and not self.goal:
            return
        self.put(page.title, groups, page.key)
        self.drawn = says

    def told(self, groups) -> list:
        """Everything a page would show, to compare: drawing it takes a while, this does not."""
        out = [P.pictures(), sorted(map(str, self.facts.get("chosen", {})))]
        for name, rows in groups:
            out.append(name)
            for row in rows:
                if row.kind in ("items", "tiles"):
                    try:
                        found = list(row.options(self.facts))
                    except (KeyError, TypeError, ValueError, AttributeError):
                        found = None
                    out.append(repr(found) if found is None or row.kind == "tiles" else
                               [(str(n), str(a), e if isinstance(e, str) else [t for t, _w in e]) for n, a, e in found])
                else:
                    out.append((row.kind, row.title, row.hint, row.picture, repr(self.value(row)), "" if callable(row.options) else repr(row.options)))
                    if row.kind == "keys":
                        out.append(self.facts.get("kept", {}).get("keys", {}).get(store.plain(row.options)))
        return out

    def find(self, text: str) -> None:
        words = text.lower().split()
        if not words:
            self.open(self.now)
            return
        hits, seen = [], set()
        sources = [(f"{p.title}" + (f" · {g}" if g else ""), rows) for p in self.pages for g, rows in p.groups]
        for name, rows in sources + self.book.everything(self.facts.get("hypr", {})):
            found = [r for r in rows if (not r.opt or r.opt not in seen)
                     and all(w in f"{name} {r.title} {r.hint} {r.words}".lower() for w in words)]
            seen.update(r.opt for r in found if r.opt)
            if found:
                hits.append((name, found[:25]))
        self.put("Search" if hits else "Nothing found", hits[:12], "search")

    def put(self, title: str, groups, key: str) -> None:
        old = self.stack.get_visible_child()
        at = old.get_vadjustment().get_value() if old and getattr(old, "key", None) == key else 0
        field, self.field = self.field, None
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["page"])
        if key == "deep":
            head = Gtk.Box(spacing=10)
            back = Gtk.Button(label="\U000f004d", css_classes=["reset", "back"], valign=Gtk.Align.CENTER, tooltip_text="Back (Esc)")
            back.connect("clicked", lambda *_: self.open(self.now))
            head.append(back)
            if self.deep_picture and P.pictures():
                head.append(picture(self.deep_picture))
            head.append(label(title, "title"))
            page.append(head)
        else:
            page.append(self.head(title, groups, key))
        if key in PARTED:
            groups = self.some(key, groups)
        self.loading = True
        self.lines = []
        heads = {}
        for name, rows in groups:
            head = label(name, "group") if name else None
            if head:
                page.append(head)
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"])
            for row in rows:
                for line in self.items(row) if row.kind == "items" else [self.tiles(row)] if row.kind == "tiles" else self.safe(row):
                    card.append(line)
                    self.lines.append((line, f"{name} {row.title} {row.hint} {row.words} {getattr(line, 'says', '')}".lower(), card, head))
            page.append(card)
            if head:
                heads[name] = head, card
        self.loading = False
        self.heads = heads
        if key not in PARTED and self.typed.get(key):
            self.sift(self.typed[key])
        self.dress()
        scroll = Gtk.ScrolledWindow(child=page, hscrollbar_policy=Gtk.PolicyType.AUTOMATIC)
        glide(scroll)
        scroll.key, scroll.finding = key, getattr(self, "finding", None)
        self.stack.add_child(scroll)
        if at or getattr(old, "key", None) == key:
            self.stack.set_transition_duration(0)
        self.stack.set_visible_child(scroll)
        self.stack.set_transition_duration(160)
        if self.field and getattr(self.book, "ENTER", False) and key != "search":
            # A page that starts with a field is typed into. A fresh answer
            # draws the page again; what was typed meanwhile stays.
            if field and getattr(old, "key", None) == key:
                self.field.set_text(field.get_text())
            self.field.grab_focus()
            self.field.set_position(-1)
        if self.goal and key != "search":
            self.reveal(scroll, heads)
        elif at:
            GLib.idle_add(lambda: scroll.get_vadjustment().set_value(at) and False)
        if old and not self.stays(old):
            GLib.timeout_add(220, lambda: self.stack.remove(old) and False)

    # ---- rows ------------------------------------------------------------
    def value(self, row: P.Row):
        if row.opt:
            d = self.facts.get("hypr", {}).get(row.opt) or self.facts["hypr"].get(row.opt.replace(":", ".")) or {}
            now = d.get("current", d.get("default"))
            if row.kind == "text":
                return ", ".join(map(str, now)) if isinstance(now, list) else "" if now == store.EMPTY else now
            parts = str(now).split()
            return int(parts[0]) if row.kind == "slider" and len(parts) == 4 and len(set(parts)) == 1 else now
        try:
            return row.get(self.facts) if row.get else None
        except (KeyError, TypeError, AttributeError):
            return None

    # ---- the top of a page: its own search, and its parts ---------------
    def head(self, title: str, groups, key: str) -> Gtk.Widget:
        whole = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        top = Gtk.Box(spacing=12)
        top.append(label(title, "title", hexpand=True))
        whole.append(top)
        if key == "search" or sum(5 if r.kind == "items" else 1 for _n, rows in groups for r in rows) < 7:
            return whole
        find = Gtk.Text(placeholder_text="Search here", css_classes=["search", "here"], valign=Gtk.Align.CENTER, text=self.typed.get(key, ""))
        find.connect("changed", lambda e: self.look_for(key, e.get_text()))
        top.append(find)
        old = self.stack.get_visible_child()
        if getattr(old, "finding", None) and old.key == key and old.finding.has_focus():
            GLib.idle_add(lambda: (find.grab_focus(), find.set_position(-1)) and False)
        self.finding = find
        names = [n for n, _rows in groups[PARTED.get(key, 0):] if n]
        if len(names) < 3:
            return whole
        pills = []
        if key in PARTED and self.part.get(key) not in names:
            self.part[key] = names[0]
        for name in names:
            pill = Gtk.Button(label=name, css_classes=["pill"] + (["on"] if key in PARTED and name == self.part[key] and not self.typed.get(key) else []), can_focus=False)
            pill.connect("clicked", lambda _b, n=name: self.turn(key, n))
            pills.append(pill)
        whole.append(strip(pills, margin_top=10))
        return whole

    def turn(self, key: str, name: str) -> None:
        """A part of the page: shown alone when the page is huge, otherwise scrolled to."""
        if key in PARTED:
            self.part[key], self.typed[key] = name, ""
            self.drawn = None
            self.show(next(p for p in self.pages if p.key == key))
        else:
            self.goal = name
            self.reveal(self.stack.get_visible_child(), self.heads)
            self.goal = ""

    def some(self, key: str, groups) -> list:
        """Hundreds of rows: one part at a time, or what the search finds in all of them."""
        words, always = self.typed.get(key, "").lower().split(), PARTED[key]
        if not words:
            return groups[:always] + [(name, rows) for name, rows in groups[always:] if name == self.part.get(key) or len(groups) - always < 3]
        hits, left = [], 60
        for name, rows in groups:
            found = [r for r in rows if all(w in f"{name} {r.title} {r.hint} {r.words}".lower() for w in words)][:left]
            left -= len(found)
            if found:
                hits.append((name, found))
        return hits or [("", [P.Row("info", "Nothing of that name", get=lambda f: "")])]

    def look_for(self, key: str, text: str) -> None:
        self.typed[key] = text
        if key not in PARTED:
            self.sift(text)
            return
        self.asked = asked = object()

        def draw():
            if asked is self.asked and self.now == key:
                self.drawn = None
                self.show(next(p for p in self.pages if p.key == key))
            return False
        GLib.timeout_add(180, draw)

    def sift(self, text: str) -> None:
        """Only what fits stays; nothing is drawn again."""
        words, left = text.lower().split(), {}
        for line, says, card, head in self.lines:
            fits = all(w in says for w in words)
            line.set_visible(fits)
            left[card] = left.get(card, False) or fits, head
        for card, (any_left, head) in left.items():
            card.set_visible(any_left)
            if head:
                head.set_visible(any_left)

    def safe(self, row: P.Row) -> list[Gtk.Widget]:
        """One value nobody expected must not take the whole page away."""
        try:
            return [self.row(row)]
        except Exception as problem:            # noqa: BLE001 - said in the log, the rest is drawn
            print(f"{row.opt or row.title}: {problem}", file=sys.stderr)
            return []

    def row(self, row: P.Row) -> Gtk.Widget:
        line = Gtk.Box(spacing=16, css_classes=["row"])
        if row.picture and P.pictures():
            line.append(picture(row.picture))
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, valign=Gtk.Align.CENTER)
        words.append(label(row.title, "name", wrap=True))
        if row.hint:
            words.append(label(row.hint, "hint", wrap=True, max_width_chars=60))
        line.append(words)
        if row.opt and row.opt in self.facts.get("chosen", {}):
            reset = Gtk.Button(label="\U000f054c", css_classes=["reset"], valign=Gtk.Align.CENTER,
                               tooltip_text="Back to the rice's own value")
            reset.connect("clicked", lambda *_: self.do(lambda: store.reset_option(row.opt)))
            line.append(reset)
        value = self.value(row)
        control = getattr(self, "make_" + row.kind)(row, value)
        if value is None and row.kind in ("switch", "slider", "choice", "list"):
            control.set_sensitive(False)        # not known yet, or not on this machine
        control.set_valign(Gtk.Align.CENTER)
        line.append(control)
        return line

    def items(self, row: P.Row) -> list[Gtk.Widget]:
        """A row per thing found: networks, devices, programs, sleeps."""
        try:
            found = list(row.options(self.facts))
        except (KeyError, TypeError, ValueError, AttributeError):
            found = []
        waiting = not found and any(name not in self.facts for name in self.book.ONLY.get(self.now, ()))
        if waiting or (not found and row.title):
            found = [("Looking…" if waiting else row.title, "", "")]
        out = []
        for name, about, end in found:
            line = Gtk.Box(spacing=8, css_classes=["row"])
            line.says = f"{name} {about}"
            words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, valign=Gtk.Align.CENTER)
            words.append(label(str(name), "name", ellipsize=Pango.EllipsizeMode.END))
            if about:
                words.append(label(str(about), "hint", ellipsize=Pango.EllipsizeMode.END))
            line.append(words)
            if isinstance(end, str):
                line.append(Gtk.Label(label=end, css_classes=["value"]))
            else:
                for text, work in end:
                    button = Gtk.Button(label=text, css_classes=["push"] + tone(text), valign=Gtk.Align.CENTER)
                    if text in ("Remove", "Forget"):
                        button.connect("clicked", lambda b, w=work, t=text, n=name: confirm(b, f"{t} {n}?", t, lambda: self.do(w)))
                    else:
                        button.connect("clicked", lambda _b, w=work: self.program(*w[1:]) if isinstance(w, tuple)
                                       else self.open(w.page) if hasattr(w, "page") else self.do(w))
                    line.append(button)
            out.append(line)
        return out

    def tiles(self, row: P.Row) -> Gtk.Widget:
        """Numbers side by side, each with a line that shows how much of it is used."""
        try:
            found = list(row.options(self.facts))
        except (KeyError, TypeError):
            found = []
        if not found:
            return label("Looking…", "row", "hint")
        grid = Gtk.Grid(column_homogeneous=True, column_spacing=8, row_spacing=8, css_classes=["tiles"])
        for i, one in enumerate(found):
            tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, css_classes=["tile", one["state"]])
            tile.append(label(one["title"], "hint"))
            tile.append(label(one["value"], "number"))
            tile.append(label(one["about"] or " ", "hint", ellipsize=Pango.EllipsizeMode.END))
            if one["part"] is not None:
                tile.append(Gtk.ProgressBar(fraction=max(0.0, min(1.0, one["part"])), margin_top=6))
            grid.attach(tile, i % 3, i // 3, 1, 1)
        return grid

    def change(self, row: P.Row, value) -> None:
        if self.loading:
            return
        def turn():
            facts = self.book.facts(self.book.COMMON | self.book.ONLY.get(self.now, {}))
            return (True, "") if bool(row.get(facts)) == bool(value) else row.set(value)
        self.do((lambda: store.set_option(row.opt, value)) if row.opt else turn if hasattr(row.set, "turns") else (lambda: row.set(value)),
                self.confirm if row.trial else None)

    def confirm(self) -> None:
        """A screen setting can leave nothing to see, so silence means no."""
        left = [12]
        text = Gtk.Label()
        bar = Gtk.Box(spacing=12, css_classes=["ask"], halign=Gtk.Align.CENTER, valign=Gtk.Align.END)
        keep, back = Gtk.Button(label="Keep it", css_classes=["push", "go"]), Gtk.Button(label="Go back", css_classes=["push", "neg"])

        def close(work):
            if left[0] < 0:
                return
            left[0] = -1
            self.over.remove_overlay(bar)
            self.do(work)

        def tick():
            if left[0] < 0:
                return False
            text.set_label(f"Does this look right? Going back in {left[0]} s")
            left[0] -= 1
            if left[0] < 0:
                left[0] = 0
                close(store.drop_screen)
                return False
            return True
        keep.connect("clicked", lambda *_: close(store.keep_screen))
        back.connect("clicked", lambda *_: close(store.drop_screen))
        for part in (text, back, keep):
            bar.append(part)
        self.over.add_overlay(bar)
        tick()
        GLib.timeout_add_seconds(1, tick)
        self.connect("close-request", lambda *_: close(store.drop_screen) and False)

    def do(self, work, after=None) -> None:
        def go():
            try:
                ok, said = work() or (True, "")
            except Exception as problem:            # noqa: BLE001 - shown to the owner
                ok, said = False, str(problem)
            GLib.idle_add(lambda: (self.done(ok, said), after() if ok and after else None) and False)
        threading.Thread(target=go, daemon=True).start()

    def done(self, ok: bool, said: str) -> None:
        self.drawn = None           # a switch that did not take has to go back
        if not ok:
            self.said.set_label((said or "That did not work").splitlines()[0])
            self.toast.set_reveal_child(True)
            GLib.timeout_add(4200, lambda: self.toast.set_reveal_child(False) and False)
        self.ask_again()

    def ask_again(self) -> None:
        if self.deep:
            self.look_deep()

        def work():
            facts = self.book.facts(self.book.COMMON | self.book.ONLY.get(self.now, {}))

            def draw():
                self.learn(facts)
                if self.deep:
                    return False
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
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, min(row.lo, value), max(row.hi, value, min(row.lo, value) + row.step), row.step)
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
        box = Gtk.Box(spacing=4, css_classes=["pills"])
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
        self.field = control
        return control

    def make_colour(self, row, value):
        return colours.Button(value or "#000000", row.options in own if (own := store.load().get("colours", {})).get("own") else False, lambda new: self.change(row, new))

    def make_button(self, row, _value):
        control = Gtk.Button(label=row.options or "Open", css_classes=["push"] + tone(row.options or ""))
        control.connect("clicked", lambda *_: self.leave(row) if row.leave else self.open(row.set.page) if hasattr(row.set, "page")
                        else self.change(row, None))
        return control

    def leave(self, row) -> None:
        """Close first, then start it: it may want the screen, or the window before."""
        self.set_visible(False)
        GLib.timeout_add(260, lambda: (row.set(None), self.close()) and False)

    # ---- shortcuts ---------------------------------------------------------
    def record(self, button: Gtk.Button, then) -> None:
        """Wait for one key combination. Hyprland hands every key over meanwhile."""
        before = button.get_label()
        button.set_label("Press the keys, Esc to cancel")
        button.add_css_class("on")
        store.run("hyprctl", "dispatch", 'hl.dsp.submap("Passthrough")')
        listen = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        over = [False]

        def stop(key=None):
            if over[0]:
                return False
            over[0] = True
            self.remove_controller(listen)
            store.run("hyprctl", "dispatch", 'hl.dsp.submap("reset")')
            button.remove_css_class("on")
            button.set_label(key or before)
            if key:
                then(key)
            return False

        def pressed(_c, value, code, state):
            name = Gdk.keyval_name(value) or ""
            if name.startswith(("Super", "Control", "Alt", "Shift", "Meta", "Hyper", "ISO_", "Caps")):
                return True
            if name == "Escape" and not state & (Gdk.ModifierType.SUPER_MASK | Gdk.ModifierType.CONTROL_MASK):
                stop()
                return True
            # The key itself, not what Shift or the Georgian layout makes of it.
            found, _keys, values = self.get_display().map_keycode(code)
            if found and values:
                name = Gdk.keyval_name(values[0]) or name
            mods = [word for mask, word in ((Gdk.ModifierType.SUPER_MASK, "SUPER"), (Gdk.ModifierType.CONTROL_MASK, "CTRL"),
                                            (Gdk.ModifierType.ALT_MASK, "ALT"), (Gdk.ModifierType.SHIFT_MASK, "SHIFT"))
                    if state & mask]
            if not mods and not name.startswith(("F", "XF86", "Print")):
                button.set_label("Add Super, Ctrl or Alt")
                return True
            stop(" + ".join(mods + [name.upper() if len(name) == 1 else name]))
            return True
        listen.connect("key-pressed", pressed)
        self.add_controller(listen)
        GLib.timeout_add_seconds(12, stop)
        self.connect("close-request", lambda *_: stop())

    def make_keys(self, row, _value):
        old = row.options
        now = self.facts["kept"].get("keys", {}).get(store.plain(old), old)
        box = Gtk.Box(spacing=8)
        if now != old:
            back = Gtk.Button(label="\U000f054c", css_classes=["reset"], tooltip_text=f"Back to {old}")
            back.connect("clicked", lambda *_: self.do(lambda: store.move_key(old, None)))
            box.append(back)
        keys = Gtk.Button(label=now or "Off", css_classes=["keycap"] + ([] if now else ["off"]),
                          tooltip_text="Click, then press the new keys")
        keys.connect("clicked", lambda b: self.record(b, lambda key: self.do(lambda: store.move_key(old, key))))
        box.append(keys)
        if now:
            off = Gtk.Button(label="\U000f0156", css_classes=["reset", "neg"], tooltip_text="Switch this shortcut off")
            off.connect("clicked", lambda *_: self.do(lambda: store.move_key(old, False)))
            box.append(off)
        return box

    def make_newkey(self, _row, _value):
        box = Gtk.Box(spacing=8)
        name = Gtk.Text(css_classes=["field"], placeholder_text="Name", width_chars=12)
        what = Gtk.Text(css_classes=["field"], placeholder_text="Command", width_chars=20)
        keys = Gtk.Button(label="Keys", css_classes=["keycap"])

        def add(key):
            if not name.get_text().strip() or not what.get_text().strip():
                self.done(False, "Give it a name and a command first")
                return
            if taken := store.key_clash(key):
                self.done(False, f"{key} already does: {taken}")
                return
            one = {"key": key, "run": what.get_text().strip(), "name": name.get_text().strip()}
            self.do(lambda: store.own_keys(store.load().get("own", {}).get("list", []) + [one]))
        keys.connect("clicked", lambda b: self.record(b, add))
        for part in (name, what, keys):
            box.append(part)
        return box

    def make_newrule(self, _row, _value):
        box = Gtk.Box(spacing=8)
        names = store.classes()
        what = [(k, v[0]) for k, v in store.RULES.items()] + [(f"ws:{n}", f"Opens on workspace {n}") for n in range(1, 11)]
        who = Gtk.DropDown.new_from_strings([n[:28] for n in names] or ["Nothing is open"])
        does = Gtk.DropDown.new_from_strings([n for _k, n in what])
        add = Gtk.Button(label="Add", css_classes=["push", "pos"], sensitive=bool(names))
        add.connect("clicked", lambda *_: self.do(lambda: store.set_rules(
            store.load().get("rules", {}).get("list", []) + [{"class": names[who.get_selected()], "what": what[does.get_selected()][0]}])))
        for part in (who, does, add):
            box.append(part)
        return box

    @staticmethod
    def app_list() -> tuple[list[tuple[str, str]], Gtk.DropDown]:
        apps = sorted(((a.get_id(), a.get_display_name()) for a in Gio.AppInfo.get_all() if a.should_show() and a.get_id()),
                      key=lambda a: a[1].lower())
        return apps, Gtk.DropDown(model=Gtk.StringList.new([n[:36] for _i, n in apps]), enable_search=True,
                                  expression=Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))

    def make_oneapp(self, _row, _value):
        box = Gtk.Box(spacing=8)
        apps, pick = self.app_list()
        button = Gtk.Button(label="Open", css_classes=["push"], sensitive=bool(apps))
        button.connect("clicked", lambda *_: self.program(*apps[pick.get_selected()]))
        box.append(pick)
        box.append(button)
        return box

    def make_newstart(self, _row, _value):
        box = Gtk.Box(spacing=8)
        apps, pick = self.app_list()
        add = Gtk.Button(label="Add", css_classes=["push", "pos"])

        def go(*_):
            app, name = apps[pick.get_selected()]
            mine = store.load().get("start", {}).get("list", [])
            if all(a["id"] != app for a in mine):
                names = [n for n in (Gio.DesktopAppInfo.new(app).get_startup_wm_class(), app.removesuffix(".desktop")) if n]
                self.do(lambda: store.set_start(mine + [{"id": app, "name": name, "names": names}]),
                        lambda: self.program(app, name))
        add.connect("clicked", go)
        box.append(pick)
        box.append(add)
        return box

    # ---- battery history -----------------------------------------------------
    def make_chart(self, _row, _value):
        now = time.time()
        points = [(float(t), int(p), s) for t, p, s, _w in self.facts.get("battery_log", []) if now - float(t) < 86400]
        area = Gtk.DrawingArea(content_width=520, content_height=130)
        accent, faint, good = (Gdk.RGBA() for _ in range(3))
        t = self.tokens
        accent.parse(t.accent.css), faint.parse(t.muted.css), good.parse(t.good.css)

        def draw(_a, c, w, h):
            left, low = 30, h - 18
            x = lambda at: left + (w - left) * (1 - (now - at) / 86400)
            y = lambda p: 6 + (low - 6) * (1 - p / 100)
            c.set_font_size(10)
            for p in (0, 50, 100):
                c.set_source_rgba(faint.red, faint.green, faint.blue, 0.22)
                c.set_line_width(1)
                c.move_to(left, round(y(p)) + 0.5)
                c.line_to(w, round(y(p)) + 0.5)
                c.stroke()
                c.set_source_rgba(faint.red, faint.green, faint.blue, 1)
                c.move_to(0, y(p) + 3)
                c.show_text(f"{p}%")
            for hours in (24, 18, 12, 6):
                c.move_to(x(now - hours * 3600), h - 2)
                c.show_text(time.strftime("%H:%M", time.localtime(now - hours * 3600)))
            if len(points) < 2:
                c.move_to(left + 90, h / 2)
                c.show_text("The history fills up while the laptop is on")
                return
            for (t0, p0, _s0), (t1, p1, s1) in zip(points, points[1:]):
                if t1 - t0 > 1500:              # asleep or off: no line where nothing was measured
                    continue
                colour = good if s1 in ("charging", "plugged", "limit") else accent
                c.set_source_rgba(colour.red, colour.green, colour.blue, 0.16)
                c.move_to(x(t0), low)
                c.line_to(x(t0), y(p0))
                c.line_to(x(t1), y(p1))
                c.line_to(x(t1), low)
                c.fill()
                c.set_source_rgba(colour.red, colour.green, colour.blue, 1)
                c.set_line_width(2)
                c.move_to(x(t0), y(p0))
                c.line_to(x(t1), y(p1))
                c.stroke()
        area.set_draw_func(draw)
        return area

    def recolour(self, now) -> None:
        """The style follows by itself; what is drawn by hand does not."""
        self.tokens = now
        if self.facts:
            self.search.get_text() or self.open(self.now)

    def make_info(self, _row, value):
        return Gtk.Label(label="" if value is None else str(value), css_classes=["value"])


def main(book=P, name: str = APP, about: str = "") -> int:
    first = sys.argv[1] if len(sys.argv) > 1 else ""
    if first in ("-h", "--help"):
        print(about.strip() or "blackwall-settings [PAGE]    the Settings app; PAGE is look, windows, input, power, all ...")
        return 0
    app = Gtk.Application(application_id=name, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    # A panel stays above every window, so Settings would open behind it.
    subprocess.Popen([str(PANELS), "close"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def start(app, line):
        # This runs in the program that is already open, if there is one.
        first = (line.get_arguments() + ["", ""])[1]
        if windows := app.get_windows():
            window = windows[-1]
            if first.partition(":")[0] in window.tabs:
                window.go_to(first)
            # Shown again, it comes to the workspace in view. Presenting alone
            # left it where it was, and the click seemed to do nothing.
            if not window.is_active():
                window.set_visible(False)
            window.present()
            return 0
        window = Window(app, first, book)
        window.colours = follow(css, window.recolour)
        window.present()
        return 0
    app.connect("command-line", start)
    return app.run(sys.argv)
