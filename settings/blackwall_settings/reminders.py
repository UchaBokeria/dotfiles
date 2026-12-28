"""Reminders: what there is to do, with states, checklists, times and alarms."""
from __future__ import annotations

import os
import json
import subprocess
import sys
import threading
from datetime import date, datetime, timedelta
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

os.environ.setdefault("GSK_RENDERER", "gl")     # Vulkan would wake a sleeping NVIDIA card

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from blackwall_theme.live import follow  # noqa: E402

from .compose import Composer, art, brief, css as compose_css, day_of, left, tasks  # noqa: E402
from .kit import EASE, glide, menu_css, pick  # noqa: E402
from . import timepick  # noqa: E402
from .songs import css as song_css  # noqa: E402

_loader = SourceFileLoader("blackwall_tools", str(Path(__file__).resolve().parents[2] / "scripts/blackwall-tools"))
T = module_from_spec(spec_from_loader(_loader.name, _loader))
_loader.exec_module(T)

COLOURS = ("#ff9f0a", "#0a84ff", "#ff453a", "#30d158", "#bf5af2", "#64d2ff")


def css(t) -> str:
    return f"""
* {{ outline: none; }}
window {{ background: linear-gradient(158deg, {t.bg.alpha(38).css}, {t.bg.alpha(54).css}); color: {t.fg.css};
          font-family: {t.font_ui}; font-size: {t.size(14)}; box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 1px 0 {t.rim_top.css}; }}
.all {{ padding: 24px 26px 10px 26px; }}
.aside {{ background: {t.sunken.css}; box-shadow: inset -1px 0 0 {t.edge.css}; }}
.side {{ padding: 22px 18px 12px 18px; }}
.save.foot {{ margin: 4px 18px 18px 18px; }}
.pills {{ background: {t.sunken_deep.css}; border-radius: 999px; padding: 5px 6px; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.filter {{ background: transparent; border: none; box-shadow: none; border-radius: 999px; padding: 4px 14px; min-height: 0; color: {t.muted.css}; font-size: {t.size(13)};
           font-weight: 500; transition: background 200ms {EASE}, color 200ms; }}
.filter:hover {{ color: {t.fg.css}; }}
.filter.on {{ background: {t.accent.css}; color: {t.on_accent.css}; }}
.title {{ font-size: {t.size(28)}; font-weight: 700; }}
.count {{ font-size: {t.size(28)}; font-weight: 300; color: {t.accent.css}; }}
.meant {{ font-size: {t.size(13)}; color: {t.muted.css}; margin: 0 6px; }}
.meant.good {{ color: {t.accent.css}; font-weight: 600; }}
.chip {{ background: {t.sunken.css}; color: {t.fg.css}; border: none; border-radius: 999px; padding: 5px 11px; min-height: 0; font-size: {t.size(13)};
         font-weight: 500; box-shadow: inset 0 0 0 1px {t.edge.css}; transition: background 180ms {EASE}; }}
.chip:hover {{ background: {t.accent_lo.css}; }}
.chip .glyph {{ font-size: {t.size(14)}; color: inherit; }}
.chip.on {{ background: {t.accent_lo.css}; color: {t.accent.css}; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.glyph {{ font-family: {t.font_icon}; }}
{menu_css(t)}
{compose_css(t)}
{timepick.css(t)}
{song_css(t)}
.day {{ font-size: {t.size(14)}; font-weight: 700; color: {t.accent.css}; margin: 14px 4px 6px 4px; }}
.card {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: 18px; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.row {{ padding: 11px 10px 11px 14px; }}
.row + .row {{ box-shadow: inset 0 1px 0 {t.edge.css}; }}
.ring {{ background: transparent; border: none; box-shadow: none; padding: 0; min-width: 24px; min-height: 24px; border-radius: 999px; }}
.about {{ font-size: {t.size(15)}; font-weight: 500; }}
.about.done {{ color: {t.faint.css}; text-decoration: line-through; }}
.at.late {{ color: {t.bad.css}; font-weight: 600; }}
.day.late {{ color: {t.bad.css}; }}
.pill {{ border: none; box-shadow: none; border-radius: 999px; padding: 3px 10px; min-height: 0; font-size: {t.size(12)}; font-weight: 600; }}
.pill.todo {{ color: {t.muted.css}; background: {t.sunken.css}; }}
.pill.doing {{ color: {t.accent.css}; background: {t.accent_lo.css}; }}
.pill.waiting {{ color: {t.warn.css}; background: {t.warn_hi.css}; }}
.pill.done {{ color: {t.good.css}; background: {t.good.alpha(18).css}; }}
.fold {{ background: transparent; border: none; box-shadow: none; padding: 0 4px; min-height: 0; border-radius: 999px; font-size: {t.size(13)}; color: {t.muted.css}; font-weight: 500; }}
.fold:hover {{ color: {t.fg.css}; }}
.fold.day {{ padding: 0; }}
levelbar trough {{ background: {t.sunken.css}; border: none; box-shadow: none; border-radius: 999px; min-height: 4px; padding: 0; }}
levelbar block {{ min-height: 4px; border-radius: 999px; border: none; background: transparent; }}
levelbar block.filled {{ background: {t.accent.css}; }}
.steps {{ margin: 4px 0 2px 0; }}
.tick {{ background: transparent; border: none; box-shadow: none; border-radius: 8px; padding: 3px 4px; min-height: 0; transition: background 160ms; }}
.tick:hover {{ background: {t.hover.css}; }}
.tick .glyph {{ font-size: {t.size(16)}; color: {t.faint.css}; }}
.tick.done .glyph {{ color: {t.accent.css}; }}
.tick .words {{ font-size: {t.size(14)}; font-weight: 400; color: {t.fg.css}; }}
.tick.done .words {{ color: {t.faint.css}; text-decoration: line-through; }}
.at {{ font-size: {t.size(13)}; color: {t.muted.css}; }}
.left {{ font-size: {t.size(13)}; color: {t.muted.css}; font-feature-settings: "tnum"; }}
.tool {{ font-family: {t.font_icon}; font-size: {t.size(15)}; background: transparent; border: none; box-shadow: none; color: {t.faint.css}; padding: 0;
         min-width: 28px; min-height: 28px; border-radius: 999px; transition: background 160ms, color 160ms; }}
.tool:hover {{ background: {t.hover.css}; color: {t.fg.css}; }}
.none .glyph {{ font-family: {t.font_icon}; font-size: {t.size(46)}; color: {t.faint.css}; }}
.none .big {{ font-size: {t.size(17)}; font-weight: 600; }}
.toast {{ background: {t.bg.css}; border-radius: 999px; padding: 7px 8px 7px 18px; margin: 16px; box-shadow: inset 0 0 0 1px {t.rim.css}, 0 6px 20px rgba(0,0,0,0.4); }}
scrollbar {{ background: transparent; border: none; }}
scrollbar slider {{ background: {t.edge.css}; border: none; border-radius: 999px; min-width: 5px; }}
"""


CAL = Path(__file__).resolve().parents[2] / "scripts/blackwall-cal"
BESIDE = "Reminders beside the calendar"        # the title hypr/lua/rules.lua places it by


def cal(*args) -> str:
    return subprocess.run([CAL, *args], capture_output=True, text=True, timeout=5).stdout


class Window(Gtk.ApplicationWindow):
    """All of it, or one day of the calendar."""

    def __init__(self, app, day: date | None = None):
        super().__init__(application=app, title=BESIDE if day else "Reminders", default_width=900 if day else 1020, default_height=680 if day else 840, decorated=False)
        self.day = day
        self.tasks = tasks.Tasks(T)
        self.shown = None
        self.taken = None           # puts back what was removed or finished last
        self.gone: set[str] = set()
        self.songs = None           # the page with Spotify's songs, once it was asked for
        self.folded: set[str] = {"Done"}
        self.only = ""              # one state, or everything

        self.write = Composer(T, self.save, self.from_spotify, day)
        self.write.add_css_class("side")
        writing = Gtk.ScrolledWindow(child=self.write, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        glide(writing)
        # The button stays in view, however long the rest gets.
        self.write.remove(self.write.go)
        self.write.go.add_css_class("foot")
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["aside"], hexpand=False)
        side.append(writing)
        side.append(self.write.go)

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, css_classes=["all"], hexpand=True)
        head = Gtk.Box(spacing=12)
        self.name = Gtk.Label(label="Reminders", css_classes=["title"], xalign=0, hexpand=True)
        head.append(self.name)
        self.count = Gtk.Label(css_classes=["count"])
        head.append(self.count)
        page.append(head)
        self.filters = {}
        pills = Gtk.Box(css_classes=["pills"], spacing=4, halign=Gtk.Align.START)
        for key, title in (("", "All"), ("today", "Today"), ("doing", "Doing"), ("waiting", "Waiting")):
            pill = Gtk.Button(label=title, css_classes=["filter"] + ["on"] * (not key), can_focus=False)
            pill.connect("clicked", lambda _b, k=key: self.sift(k))
            self.filters[key] = pill
            pills.append(pill)
        if not day:
            page.append(pills)

        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_bottom=14)
        scroller = Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        glide(scroller)
        none = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, valign=Gtk.Align.CENTER, css_classes=["none"])
        none.append(Gtk.Label(label="󰂚", css_classes=["glyph"]))
        none.append(Gtk.Label(label="Nothing on this day" if day else "Nothing to do", css_classes=["big"]))
        none.append(Gtk.Label(label="With a time it reminds you, without one it waits here", css_classes=["at"]))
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
        both = Gtk.Box()
        both.append(side)
        both.append(page)
        over = Gtk.Overlay(child=both)
        over.add_overlay(self.toast)
        self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT, transition_duration=240)
        self.pages.add_named(over, "main")
        self.set_child(self.pages)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.connect("close-request", lambda *_: self.songs and self.songs.leave())
        self.draw()
        GLib.timeout_add_seconds(5, self.draw)
        self.write.main.text.grab_focus()

    def show_day(self, day: date) -> None:
        self.day = self.write.day = day
        self.shown = None
        self.write.clear()
        self.draw()

    def key(self, _c, key, _code, state) -> bool:
        if self.songs and self.pages.get_visible_child() is self.songs:
            if key == Gdk.KEY_Escape:
                self.songs.field.set_text("") if self.songs.field.get_text() else self.main_page()
            return key == Gdk.KEY_Escape
        if key == Gdk.KEY_Escape:
            self.close() if self.write.empty() else self.write.clear()
            return True
        if key == Gdk.KEY_z and state & Gdk.ModifierType.CONTROL_MASK and self.taken and self.write.empty():
            self.undo()
            return True
        return False

    def from_spotify(self) -> None:
        """Another page of this window: search, click, and it is chosen."""
        if not self.songs:
            from .songs import Songs
            self.songs = Songs(lambda sound: (self.write.set_sound(sound), self.main_page()), self.main_page)
            self.pages.add_named(self.songs, "songs")
        self.pages.set_visible_child_name("songs")
        self.songs.enter((self.write.line.way.get("sound") or {}).get("uri", ""))

    def main_page(self) -> None:
        self.songs.leave()
        self.pages.set_visible_child_name("main")
        self.write.line.text.grab_focus()

    # ---- changing things -------------------------------------------------
    def save(self, ident: str, fields: dict) -> None:
        """From the lines above: a new one, or one that was rewritten."""
        def act(task: dict) -> None:
            before = {one["id"]: one for one in task["steps"]}
            fields["steps"] = [before.get(one["id"], {}) | {k: v for k, v in one.items() if k != "timer" or one["id"] not in before} for one in fields["steps"]]
            if fields["status"] == "done" and task["status"] != "done":
                fields["finished"] = datetime.now().timestamp()
            task.update(fields)
        if not ident or ident in self.gone:
            fresh = tasks.new(fields["text"])
            self.work(lambda: self.tasks.add(fresh | fields))
        else:
            self.work(lambda: self.tasks.change(ident, act))

    def work(self, act) -> None:
        """systemd takes a moment for each timer; the window does not wait for it."""
        def run():
            try:
                act()
            except (OSError, ValueError, SystemExit) as why:
                T.tell("Reminder", str(why))
            GLib.idle_add(lambda: self.draw() and False)
            subprocess.run([CAL.with_name("blackwall-cal-ui"), "again"], timeout=5)        # the dots in the calendar
        threading.Thread(target=run, daemon=False).start()

    def state(self, task: dict, name: str) -> None:
        before = task["status"]
        self.work(lambda: self.tasks.state(task["id"], name))
        if name == "done":
            self.offer(task["text"], lambda: self.tasks.state(task["id"], before), "done")

    def take(self, task: dict) -> None:
        self.gone.add(task["id"])

        def again() -> None:
            self.gone.discard(task["id"])
            self.tasks.add(task)
        self.work(lambda: self.tasks.remove(task["id"]))
        self.offer(task["text"], again)

    def later(self, task: dict) -> None:
        def act(one: dict) -> None:
            one["at"] = (max(tasks.due(one), datetime.now()) + timedelta(minutes=10)).strftime(tasks.FORMAT)
        self.work(lambda: self.tasks.change(task["id"], act))

    def take_plan(self, about: str, index: int, done: bool) -> None:
        iso = self.day.isoformat()

        def again() -> None:
            cal("add", iso, about)
            if done:
                cal("toggle", iso, str(len(json.loads(cal("items", iso) or "[]")) - 1))
        self.work(lambda: cal("remove", iso, str(index)))
        self.offer(about, again)

    def offer(self, about: str, again, what: str = "removed") -> None:
        """Say what is gone, and keep the way back for a moment."""
        self.taken = again
        self.said.set_text(f"“{about[:28]}{'…' if len(about) > 28 else ''}” {what}")
        self.toast.set_reveal_child(True)
        GLib.timeout_add_seconds(6, lambda: self.taken is again and self.toast.set_reveal_child(False) and False)
        self.draw()

    def undo(self) -> None:
        if self.taken:
            self.work(self.taken)
        self.taken = None
        self.toast.set_reveal_child(False)
        self.draw()

    # ---- the list --------------------------------------------------------
    def sift(self, only: str) -> None:
        self.only = only
        for key, pill in self.filters.items():
            (pill.add_css_class if key == only else pill.remove_css_class)("on")
        self.draw()

    def next(self, task: dict) -> datetime | None:
        """The first time in it that still matters."""
        return min((at for one in (task, *task["steps"]) if not tasks.over(one) and (at := tasks.due(one))), default=None)

    def here(self, task: dict) -> bool:
        if task["id"] in self.gone:
            return False
        if self.only in tasks.STATES:
            return task["status"] == self.only
        if self.only == "today":
            at = self.next(task)
            return task["status"] != "done" and bool(at) and at.date() <= date.today()
        iso = self.day and self.day.isoformat()
        return not self.day or iso in (task["day"], *(one["at"][:10] for one in (task, *task["steps"])))

    def draw(self) -> bool:
        now = datetime.now()
        parts: dict[str, list] = {}
        found = [t for t in self.tasks.gather() if self.here(t)]
        for task in sorted(found, key=lambda t: (self.next(t) or datetime.max, t["id"])):
            at = self.next(task)
            part = ("Done" if task["status"] == "done" else "To do" if self.day else "Late" if at and at < now else day_of(at, now) if at else
                    f"{date.fromisoformat(task['day']):%A, %-d %B}" if task["day"] else "Any time")
            parts.setdefault(part, []).append(task)
        plans = json.loads(cal("items", self.day.isoformat()) or "[]") if self.day else []
        if self.day:
            self.name.set_text(f"{self.day:%A} {self.day.day}")
        # The words that change by themselves are part of it, so the list is drawn again only when it looks different.
        shown = json.dumps([self.only, parts, plans, sorted(self.folded), [self.about(t, now) for t in found]])
        if shown == self.shown:
            return True
        self.shown = shown
        while child := self.list.get_first_child():
            self.list.remove(child)
        for part in sorted(parts, key=lambda p: (p == "Done", p == "Any time", p != "Late")):
            card = self.part(part, len(parts[part]))
            for task in parts[part] if card else ():
                card.append(self.row(task, now))
        if plans and (card := self.part("Plans", len(plans))):
            for one in plans:
                card.append(self.plan(one["text"], one["i"], one["done"]))
        many = sum(t["status"] != "done" for t in found) + sum(not one["done"] for one in plans)
        self.count.set_text(str(many) if many else "")
        self.stack.set_visible_child_name("list" if found or plans else "none")
        return True

    def part(self, name: str, many: int) -> Gtk.Box | None:
        """A heading and its card; the finished ones are folded away."""
        if name == "Done":
            away = name in self.folded
            head = Gtk.Button(child=self.heading("done", f"Done  {many}  {'󰅀' if away else '󰅃'}"), css_classes=["fold", "day"], halign=Gtk.Align.START, can_focus=False)
            head.connect("clicked", lambda *_: self.fold(name))
            self.list.append(head)
            if away:
                return None
        else:
            picture = {"Late": "warning", "Any time": "idle", "To do": "reminders"}.get(name, "calendar")
            self.list.append(self.heading(picture, name, "day", *["late"] * (name == "Late")))
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"])
        self.list.append(card)
        return card

    @staticmethod
    def heading(picture: str, title: str, *styles) -> Gtk.Widget:
        box = Gtk.Box(spacing=9, css_classes=list(styles))
        box.append(art(picture, 22))
        box.append(Gtk.Label(label=title, xalign=0))
        return box

    def fold(self, what: str) -> None:
        self.folded ^= {what}
        self.draw()

    def about(self, task: dict, now: datetime) -> str:
        """The line under a task."""
        at, bits = tasks.due(task), []
        if at:
            day = "" if at.date() == now.date() or self.day and at.date() == self.day else f"{at:%a %-d %b} "
            bits.append(f"{day}{at:%H:%M}")
            if task["status"] != "done":
                bits.append(left(at, now))
        return "  ·  ".join(bits)

    def ring(self, about: str, tip: str, act, full: bool = False) -> Gtk.Widget:
        colour = Gdk.RGBA()
        colour.parse(COLOURS[sum(map(ord, about)) % len(COLOURS)])
        area = Gtk.DrawingArea(content_width=22, content_height=22)

        def paint(area, cr, w, h):
            cr.set_source_rgba(colour.red, colour.green, colour.blue, 1)
            cr.set_line_width(2)
            cr.arc(w / 2, h / 2, w / 2 - 2, 0, 6.2832)
            cr.stroke()
            if full or area.get_state_flags() & Gtk.StateFlags.PRELIGHT:
                cr.arc(w / 2, h / 2, w / 2 - 5.5, 0, 6.2832)
                cr.fill()
        area.set_draw_func(paint)
        area.connect("state-flags-changed", lambda a, _f: a.queue_draw())
        button = Gtk.Button(child=area, css_classes=["ring"], valign=Gtk.Align.CENTER, tooltip_text=tip, can_focus=False)
        button.connect("clicked", lambda *_: act())
        return button

    def plan(self, about: str, index: int, done: bool) -> Gtk.Widget:
        """From the calendar file: plans written before there were tasks."""
        iso = self.day.isoformat()
        row = Gtk.Box(css_classes=["row"], spacing=12)
        row.append(self.ring(about, "Not done" if done else "Done", lambda: self.work(lambda: cal("toggle", iso, str(index))), done))
        row.append(Gtk.Label(label=about, css_classes=["about", "done"] if done else ["about"], xalign=0, hexpand=True, wrap=True,
                             wrap_mode=Pango.WrapMode.WORD_CHAR))
        row.append(self.tool("󰅖", "Take it off the list", lambda: self.take_plan(about, index, done)))
        self.menu(row, [("󰄬", "Not done" if done else "Done", lambda: self.work(lambda: cal("toggle", iso, str(index)))),
                        ("󰩹", "Remove", lambda: self.take_plan(about, index, done))])
        return row

    def tool(self, sign: str, tip: str, act) -> Gtk.Widget:
        button = Gtk.Button(label=sign, css_classes=["tool"], valign=Gtk.Align.CENTER, tooltip_text=tip, can_focus=False)
        button.connect("clicked", lambda *_: act())
        return button

    def row(self, task: dict, now: datetime) -> Gtk.Widget:
        done, at = task["status"] == "done", tasks.due(task)
        whole = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["row"], spacing=4)
        row = Gtk.Box(spacing=12)
        row.append(self.ring(task["text"], "Not done" if done else "Done", lambda: self.state(task, "todo" if done else "done"), done))
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, spacing=1, valign=Gtk.Align.CENTER)
        text.append(Gtk.Label(label=task["text"], css_classes=["about"] + ["done"] * done, xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR))
        if words := self.about(task, now):
            under = Gtk.Box(spacing=6)
            under.append(Gtk.Label(label=words, css_classes=["at"] + ["late"] * bool(at and at < now and not done), xalign=0, ellipsize=Pango.EllipsizeMode.END))
            if at and task["way"].get("alarm"):
                under.append(art("bell", 16))
            text.append(under)
        row.append(text)
        pill = Gtk.Button(label=tasks.STATES[task["status"]], css_classes=["pill", task["status"]], valign=Gtk.Align.CENTER, can_focus=False, tooltip_text="Change the state")
        states = [("󰄬" if name == task["status"] else " ", title, lambda n=name: self.state(task, n)) for name, title in tasks.STATES.items()]
        pill.connect("clicked", lambda b: self.open_menu(b, 0, b.get_height(), states))
        row.append(pill)
        does = [("󰏫", "Change it", lambda: self.write.load(task)), ("󰅖", "Remove", lambda: self.take(task))]
        if at and not done:
            does.insert(0, ("󰒲", "Ten minutes later", lambda: self.later(task)))
        tools = Gtk.Box()
        for sign, tip, act in does:
            tools.append(self.tool(sign, tip, act))
        row.append(tools)
        whole.append(row)
        self.menu(row, does + states)
        if task["steps"]:
            whole.append(self.checklist(task, now))
        return whole

    def checklist(self, task: dict, now: datetime) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["steps"], margin_start=34, spacing=2)
        ready, many = tasks.progress(task)
        head = Gtk.Box(spacing=10)
        away = task["id"] in self.folded
        fold = Gtk.Button(label=f"{ready} of {many}  {'󰅀' if away else '󰅃'}", css_classes=["fold"], can_focus=False, tooltip_text="Show the steps" if away else "Hide the steps")
        fold.connect("clicked", lambda *_: self.fold(task["id"]))
        head.append(fold)
        bar = Gtk.LevelBar(min_value=0, max_value=many, value=ready, hexpand=True, valign=Gtk.Align.CENTER, margin_end=8)
        for name in ("low", "high", "full"):        # its own colours for little and much
            bar.remove_offset_value(name)
        head.append(bar)
        box.append(head)
        for one in task["steps"] if not away else ():
            line = Gtk.Box(spacing=8)
            line.append(Gtk.Label(label="󰄲" if one["done"] else "󰄱", css_classes=["glyph"]))
            line.append(Gtk.Label(label=one["text"], css_classes=["words"], xalign=0, hexpand=True, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR))
            if at := tasks.due(one):
                if one["way"].get("alarm"):
                    line.append(art("bell", 16))
                late = at < now and not tasks.over(one) and task["status"] != "done"
                line.append(Gtk.Label(label=brief(at, now), css_classes=["at"] + ["late"] * late))
            button = Gtk.Button(child=line, css_classes=["tick"] + ["done"] * one["done"], can_focus=False)
            button.connect("clicked", lambda _b, i=one["id"]: self.work(lambda: self.tasks.tick(task["id"], i)))
            box.append(button)
        return box

    def open_menu(self, at: Gtk.Widget, x: float, y: float, does: list) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_size_request(190, -1)
        # It hangs on the page: the row is drawn again while the menu is open.
        page = self.stack
        pop = Gtk.Popover(child=box, has_arrow=False, halign=Gtk.Align.START)
        pop.set_parent(page)
        _ok, place = at.compute_bounds(page)
        spot = Gdk.Rectangle()
        spot.x, spot.y, spot.width, spot.height = int(place.get_x() + x), int(place.get_y() + y), 1, 6
        pop.set_pointing_to(spot)
        pop.connect("closed", lambda p: GLib.idle_add(lambda: p.unparent() and False))
        for sign, title, act in does:
            box.append(pick(sign, title, lambda a=act: (pop.popdown(), a())))
        pop.popup()

    def menu(self, row: Gtk.Widget, does: list) -> None:
        """The same things by right click."""
        right = Gtk.GestureClick(button=3)
        right.connect("pressed", lambda _g, _n, x, y: self.open_menu(row, x + 10, y, does))
        row.add_controller(right)


def main() -> int:
    GLib.set_prgname("dev.blackwall.reminders")
    app = Gtk.Application(application_id="dev.blackwall.reminders", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)

    def start(app, line) -> int:
        if not getattr(app, "style", None):
            app.style = follow(css)
        words = line.get_arguments()[1:]
        try:
            day = date.fromisoformat(words[words.index("--day") + 1]) if "--day" in words else None
        except (ValueError, IndexError):
            line.printerr_literal("--day needs a date like 2026-12-31\n")
            return 2
        window = next((w for w in app.get_windows() if bool(w.day) == bool(day)), None)
        if window and day:
            window.show_day(day)
        (window or Window(app, day)).present()
        return 0
    app.connect("command-line", start)
    return app.run(sys.argv)
