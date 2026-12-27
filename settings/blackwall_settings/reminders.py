"""Reminders: write one down in a line, see what is coming, take one back."""
from __future__ import annotations

import os
import re
import sys
import threading
from datetime import datetime, timedelta
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

os.environ.setdefault("GSK_RENDERER", "gl")     # Vulkan would wake a sleeping NVIDIA card

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from blackwall_theme.live import follow  # noqa: E402

from .kit import EASE, glide  # noqa: E402

_loader = SourceFileLoader("blackwall_tools", str(Path(__file__).resolve().parents[2] / "scripts/blackwall-tools"))
T = module_from_spec(spec_from_loader(_loader.name, _loader))
_loader.exec_module(T)

QUICK = [("10 min", "10m"), ("30 min", "30m"), ("1 hour", "1h"), ("Tonight", "20:00"), ("Tomorrow", "tomorrow 9:00")]
COLOURS = ("#ff9f0a", "#0a84ff", "#ff453a", "#30d158", "#bf5af2", "#64d2ff")


def css(t) -> str:
    return f"""
* {{ outline: none; }}
window {{ background: linear-gradient(158deg, {t.bg.alpha(38).css}, {t.bg.alpha(54).css}); color: {t.fg.css};
          font-family: {t.font_ui}; font-size: 13px; box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 1px 0 {t.rim_top.css}; }}
.all {{ padding: 24px 24px 10px 24px; }}
.title {{ font-size: 28px; font-weight: 700; }}
.count {{ font-size: 28px; font-weight: 300; color: {t.accent.css}; }}
.write {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: 18px; padding: 6px 8px 6px 16px;
          box-shadow: inset 0 0 0 1px {t.edge.css}; transition: box-shadow 200ms {EASE}; }}
.write:focus-within {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.write text {{ font-size: 15px; min-height: 32px; }}
.write placeholder {{ color: {t.faint.css}; }}
.add {{ font-family: {t.font_icon}; font-size: 17px; border: none; box-shadow: none; border-radius: 999px; min-width: 32px; min-height: 32px; padding: 0;
        background: {t.accent.css}; color: {t.on_accent.css}; transition: opacity 200ms, transform 200ms {EASE}; }}
.add:disabled {{ opacity: 0.25; transform: scale(0.86); }}
.meant {{ font-size: 12px; color: {t.muted.css}; margin: 0 6px; }}
.meant.good {{ color: {t.accent.css}; font-weight: 600; }}
.chip {{ background: {t.sunken.css}; color: {t.fg.css}; border: none; border-radius: 999px; padding: 5px 13px; min-height: 0; font-size: 12px;
         font-weight: 500; box-shadow: inset 0 0 0 1px {t.edge.css}; transition: background 180ms {EASE}; }}
.chip:hover {{ background: {t.accent_lo.css}; }}
.day {{ font-size: 13px; font-weight: 700; color: {t.accent.css}; margin: 14px 4px 6px 4px; }}
.card {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: 18px; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.row {{ padding: 11px 10px 11px 14px; }}
.row + .row {{ box-shadow: inset 0 1px 0 {t.edge.css}; }}
.ring {{ background: transparent; border: none; box-shadow: none; padding: 0; min-width: 24px; min-height: 24px; border-radius: 999px; }}
.about {{ font-size: 14px; font-weight: 500; }}
.at {{ font-size: 12px; color: {t.muted.css}; }}
.left {{ font-size: 12px; color: {t.muted.css}; font-feature-settings: "tnum"; }}
.tool {{ font-family: {t.font_icon}; font-size: 14px; background: transparent; border: none; box-shadow: none; color: {t.faint.css}; padding: 0;
         min-width: 28px; min-height: 28px; border-radius: 999px; transition: background 160ms, color 160ms; }}
.tool:hover {{ background: {t.hover.css}; color: {t.fg.css}; }}
.none .glyph {{ font-family: {t.font_icon}; font-size: 46px; color: {t.faint.css}; }}
.none .big {{ font-size: 16px; font-weight: 600; }}
.toast {{ background: {t.bg.css}; border-radius: 999px; padding: 7px 8px 7px 18px; margin: 16px; box-shadow: inset 0 0 0 1px {t.rim.css}, 0 6px 20px rgba(0,0,0,0.4); }}
scrollbar {{ background: transparent; border: none; }}
scrollbar slider {{ background: {t.edge.css}; border: none; border-radius: 999px; min-width: 5px; }}
"""


def coming() -> list[tuple[datetime, str, str]]:
    """(when, about, file name), the next one first."""
    out = []
    for note in (T.STATE / "reminders").glob("blackwall-remind-*"):
        try:
            out.append((datetime.strptime(note.name.split("-")[2], "%Y%m%d%H%M"), note.read_text(), note.name))
        except (OSError, ValueError, IndexError):
            continue
    return sorted(out)


def day_of(at: datetime, now: datetime) -> str:
    gap = (at.date() - now.date()).days
    return "Today" if gap <= 0 else "Tomorrow" if gap == 1 else f"{at:%A}" if gap < 7 else f"{at:%A, %-d %B}"


def left(at: datetime, now: datetime) -> str:
    minutes = max(0, round((at - now).total_seconds() / 60))
    if minutes < 1:
        return "now"
    if minutes < 60:
        return f"in {minutes} min"
    if minutes < 24 * 60:
        return f"in {minutes // 60} h" + (f" {minutes % 60} min" if minutes % 60 else "")
    days = (at.date() - now.date()).days
    return f"in {days} day" + ("s" if days > 1 else "")


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Reminders", default_width=480, default_height=620, decorated=False)
        self.shown = None
        self.taken: tuple | None = None
        self.gone: set[str] = set()
        self.changing = ""          # the reminder being rewritten; it stays until the new one is saved
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, css_classes=["all"])

        head = Gtk.Box()
        head.append(Gtk.Label(label="Reminders", css_classes=["title"], xalign=0, hexpand=True))
        self.count = Gtk.Label(css_classes=["count"])
        head.append(self.count)
        page.append(head)

        write = Gtk.Box(css_classes=["write"], spacing=8, margin_top=6)
        self.text = Gtk.Text(placeholder_text="20m tea", hexpand=True)
        self.text.connect("changed", lambda *_: self.read())
        self.text.connect("activate", lambda *_: self.add())
        self.go = Gtk.Button(label="󰁝", css_classes=["add"], valign=Gtk.Align.CENTER, sensitive=False, can_focus=False)
        self.go.connect("clicked", lambda *_: self.add())
        write.append(self.text)
        write.append(self.go)
        page.append(write)
        self.meant = Gtk.Label(css_classes=["meant"], xalign=0, ellipsize=Pango.EllipsizeMode.END)
        page.append(self.meant)

        chips = Gtk.Box(spacing=6)
        for name, words in QUICK:
            chip = Gtk.Button(label=name, css_classes=["chip"], can_focus=False)
            chip.connect("clicked", lambda _b, w=words: self.time(w))
            chips.append(chip)
        page.append(chips)

        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_bottom=14)
        scroller = Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        glide(scroller)
        none = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, valign=Gtk.Align.CENTER, css_classes=["none"])
        none.append(Gtk.Label(label="󰂚", css_classes=["glyph"]))
        none.append(Gtk.Label(label="Nothing to come", css_classes=["big"]))
        none.append(Gtk.Label(label="Write a time and what it is about", css_classes=["at"]))
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=180, vexpand=True)
        self.stack.add_named(scroller, "list")
        self.stack.add_named(none, "none")
        page.append(self.stack)

        self.toast = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_UP, valign=Gtk.Align.END, halign=Gtk.Align.CENTER)
        inside = Gtk.Box(css_classes=["toast"], spacing=12)
        self.said = Gtk.Label()
        back = Gtk.Button(label="Undo", css_classes=["chip"], can_focus=False)
        back.connect("clicked", lambda *_: self.undo())
        inside.append(self.said)
        inside.append(back)
        self.toast.set_child(inside)
        over = Gtk.Overlay(child=page)
        over.add_overlay(self.toast)
        self.set_child(over)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.read()
        self.draw()
        GLib.timeout_add_seconds(5, self.draw)
        self.text.grab_focus()

    def key(self, _c, key, _code, state) -> bool:
        if key == Gdk.KEY_Escape:
            self.changing = ""
            self.text.set_text("") if self.text.get_text() else self.close()
            return True
        if key == Gdk.KEY_z and state & Gdk.ModifierType.CONTROL_MASK and self.taken and not self.text.get_text():
            self.undo()
            return True
        return False

    # ---- writing ---------------------------------------------------------
    def understood(self):
        try:
            return T.when(self.text.get_text(), datetime.now())
        except ValueError:
            return None

    def read(self) -> None:
        found, typed = self.understood(), self.text.get_text().strip()
        self.go.set_sensitive(bool(found))
        (self.meant.add_css_class if found else self.meant.remove_css_class)("good")
        if found:
            now = datetime.now()
            self.meant.set_text(f"{day_of(found[0], now)} at {found[0]:%H:%M}, {left(found[0], now)}")
        elif typed:
            self.meant.set_text("Start with a time: 20m, 1h30m, 15:30, tomorrow 9:00, fri 10:00")
        else:
            self.meant.set_text("20m tea   ·   15:30 call   ·   fri 10:00 bank")

    def time(self, words: str) -> None:
        """Put another time in front of what is already written."""
        found = self.understood()
        about = found[1] if found else self.text.get_text().strip()
        self.text.set_text(f"{words} {about}")
        self.text.grab_focus()
        self.text.set_position(-1)

    def add(self) -> None:
        if self.understood():
            old, self.changing = self.changing, ""
            words = self.text.get_text()
            self.text.set_text("")
            self.work(lambda: (T.set_reminder(words), old and T.drop(old)))

    def work(self, act) -> None:
        """systemd takes a moment for each timer; the window does not wait for it."""
        def run():
            try:
                act()
            except (OSError, ValueError, SystemExit) as why:
                T.tell("Reminder", str(why))
            GLib.idle_add(lambda: self.draw() and False)
        threading.Thread(target=run, daemon=False).start()

    def take(self, at: datetime, about: str, name: str) -> None:
        self.gone.add(name)
        self.work(lambda: T.drop(name))
        self.taken = (at, about)
        self.said.set_text(f"“{about[:28]}{'…' if len(about) > 28 else ''}” removed")
        self.toast.set_reveal_child(True)
        this = self.taken
        GLib.timeout_add_seconds(6, lambda: self.taken is this and self.toast.set_reveal_child(False) and False)
        self.draw()

    def undo(self) -> None:
        if self.taken and self.taken[0] > datetime.now():
            words = f"{self.taken[0]:%Y-%m-%d %H:%M} {self.taken[1]}"
            self.work(lambda: T.set_reminder(words))
        self.taken = None
        self.toast.set_reveal_child(False)
        self.draw()

    def later(self, about: str, name: str, words: str) -> None:
        self.work(lambda: (T.set_reminder(f"{words} {about}"), T.drop(name)))

    # ---- the list --------------------------------------------------------
    def draw(self) -> bool:
        now = datetime.now()
        found = [one for one in coming() if one[2] not in self.gone]
        shown = [(at, about, name, left(at, now)) for at, about, name in found]
        if shown != self.shown:
            self.shown = shown
            while child := self.list.get_first_child():
                self.list.remove(child)
            card, day = None, ""
            for at, about, name, rest in shown:
                if day_of(at, now) != day:
                    day = day_of(at, now)
                    self.list.append(Gtk.Label(label=day, css_classes=["day"], xalign=0))
                    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"])
                    self.list.append(card)
                card.append(self.row(at, about, name, rest))
            self.count.set_text(str(len(shown)) if shown else "")
            self.stack.set_visible_child_name("list" if shown else "none")
        return True

    def row(self, at, about, name, rest) -> Gtk.Widget:
        row = Gtk.Box(css_classes=["row"], spacing=12)
        colour = Gdk.RGBA()
        colour.parse(COLOURS[sum(map(ord, about)) % len(COLOURS)])
        ring = Gtk.DrawingArea(content_width=22, content_height=22)

        def paint(area, cr, w, h):
            cr.set_source_rgba(colour.red, colour.green, colour.blue, 1)
            cr.set_line_width(2)
            cr.arc(w / 2, h / 2, w / 2 - 2, 0, 6.2832)
            cr.stroke()
            if area.get_state_flags() & Gtk.StateFlags.PRELIGHT:
                cr.arc(w / 2, h / 2, w / 2 - 5.5, 0, 6.2832)
                cr.fill()
        ring.set_draw_func(paint)
        ring.connect("state-flags-changed", lambda a, _f: a.queue_draw())
        done = Gtk.Button(child=ring, css_classes=["ring"], valign=Gtk.Align.CENTER, tooltip_text="Done, do not remind me", can_focus=False)
        done.connect("clicked", lambda *_: self.take(at, about, name))
        row.append(done)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, spacing=1)
        text.append(Gtk.Label(label=about, css_classes=["about"], xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR))
        text.append(Gtk.Label(label=f"{at:%H:%M}  ·  {rest}", css_classes=["at"], xalign=0))
        row.append(text)
        for glyph, tip, act in (("󰒲", "Ten minutes later", lambda: self.later(about, name, f"{at + timedelta(minutes=10):%Y-%m-%d %H:%M}")),
                                ("󰏫", "Change it", lambda: self.change(at, about, name))):
            button = Gtk.Button(label=glyph, css_classes=["tool"], valign=Gtk.Align.CENTER, tooltip_text=tip, can_focus=False)
            button.connect("clicked", lambda _b, a=act: a())
            row.append(button)
        return row

    def change(self, at, about, name) -> None:
        day = "" if at.date() == datetime.now().date() else f"{at:%Y-%m-%d} "
        self.changing = name
        self.text.set_text(f"{day}{at:%H:%M} {about}")
        self.text.grab_focus()
        self.text.set_position(-1)


def main() -> int:
    GLib.set_prgname("dev.blackwall.reminders")
    app = Gtk.Application(application_id="dev.blackwall.reminders", flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def activate(app):
        if not getattr(app, "style", None):
            app.style = follow(css)
        (app.get_active_window() or Window(app)).present()
    app.connect("activate", activate)
    return app.run([])
