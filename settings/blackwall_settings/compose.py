"""Writing a task: its words, a state, a checklist, and for each line a time and an alarm.

Every line works the same way. The one that has the cursor is the one the times and
the alarm below belong to.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from gi.repository import Gdk, GLib, Gtk, Pango

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import blackwall_tasks as tasks  # noqa: E402

from . import timepick  # noqa: E402
from .due import said, spotify_uri  # noqa: E402
from .kit import EASE, glyph, pick  # noqa: E402

SOON = [("10 min", 10), ("30 min", 30), ("1 hour", 60), ("2 hours", 120), ("4 hours", 240)]
PARTS = [("Night", 0), ("Morning", 6), ("Afternoon", 12), ("Evening", 18)]


def css(t) -> str:
    states = {"todo": (t.muted, t.sunken), "doing": (t.accent, t.accent_lo), "waiting": (t.warn, t.warn_hi), "done": (t.good, t.good.alpha(18))}
    return f"""
.write {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: 18px; padding: 6px 8px;
          box-shadow: inset 0 0 0 1px {t.edge.css}; transition: box-shadow 200ms {EASE}; }}
.write:focus-within {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.write text {{ min-height: 30px; }}
.write .first text {{ font-size: {t.size(16)}; }}
.write placeholder {{ color: {t.faint.css}; }}
.line {{ border-radius: 12px; padding: 0 0 0 10px; min-height: 34px; transition: background 160ms; }}
.line.step.here {{ background: {t.sunken.css}; }}
.line .box {{ font-family: {t.font_icon}; font-size: {t.size(15)}; color: {t.faint.css}; }}
.when-badge {{ background: {t.accent_lo.css}; color: {t.accent.css}; border: none; box-shadow: none; border-radius: 999px; padding: 2px 10px; min-height: 0;
               font-size: {t.size(12)}; font-weight: 600; }}
.when-badge:hover {{ background: {t.accent_edge.css}; }}
.when-badge.over {{ background: {t.bad_hi.css}; color: {t.bad.css}; }}
.more {{ background: transparent; border: none; box-shadow: none; border-radius: 999px; padding: 4px 10px; min-height: 0; color: {t.muted.css}; font-size: {t.size(13)}; font-weight: 500; }}
.more:hover {{ background: {t.hover.css}; color: {t.fg.css}; }}
.add {{ font-family: {t.font_icon}; font-size: {t.size(17)}; border: none; box-shadow: none; border-radius: 999px; min-width: 32px; min-height: 32px; padding: 0;
        background: {t.accent.css}; color: {t.on_accent.css}; transition: opacity 200ms, transform 200ms {EASE}; }}
.add:disabled {{ opacity: 0.25; transform: scale(0.86); }}
.state {{ border: none; box-shadow: none; border-radius: 999px; padding: 3px 10px; min-height: 0; font-size: {t.size(12)}; font-weight: 600;
          background: transparent; color: {t.faint.css}; transition: background 180ms {EASE}, color 180ms; }}
.state:hover {{ background: {t.hover.css}; }}
{"".join(f".state.{name}.on {{ color: {fg.css}; background: {bg.css}; }}" for name, (fg, bg) in states.items())}
.part {{ font-size: {t.size(11)}; font-weight: 600; color: {t.faint.css}; margin-left: 4px; }}
.hour, .weekday-chip {{ background: {t.sunken.css}; color: {t.fg.css}; border: none; box-shadow: none; border-radius: 9px; padding: 4px 0; min-height: 0; min-width: 0;
         font-size: {t.size(12)}; font-weight: 500; font-feature-settings: "tnum"; transition: background 160ms {EASE}, color 160ms; }}
.hour:hover, .weekday-chip:hover {{ background: {t.accent_lo.css}; }}
.hour:disabled {{ opacity: 0.32; }}
.weekday-chip.on {{ background: {t.accent_lo.css}; color: {t.accent.css}; font-weight: 600; }}
.hour.on {{ background: {t.accent.css}; color: {t.on_accent.css}; font-weight: 700; }}
"""


def song() -> tuple[str, str, bool]:
    """What Spotify has open: its URI, title with artist, and whether it plays. An advert has no URI."""
    line = said("playerctl", "-p", "spotify", "metadata", "--format", "{{mpris:trackid}}\t{{title}}, {{artist}}\t{{status}}")
    track, name, state = (line.split("\t") + ["", "", ""])[:3]
    return spotify_uri(track.replace("/com/", "").replace("/", ":")), name, state == "Playing"


def short(text: str, many: int = 30) -> str:
    return text if len(text) <= many else text[:many - 1].rstrip() + "…"


def day_of(at: datetime, now: datetime) -> str:
    gap = (at.date() - now.date()).days
    return "Today" if gap == 0 else "Yesterday" if gap == -1 else "Tomorrow" if gap == 1 else f"{at:%A}" if 0 < gap < 7 else f"{at:%A, %-d %B}"


def left(at: datetime, now: datetime) -> str:
    minutes = round((at - now).total_seconds() / 60)
    if minutes < 0:
        return "late"
    if minutes < 1:
        return "now"
    if minutes < 60:
        return f"in {minutes} min"
    if minutes < 24 * 60:
        return f"in {minutes // 60} h" + (f" {minutes % 60} min" if minutes % 60 else "")
    days = (at.date() - now.date()).days
    return f"in {days} day" + ("s" if days > 1 else "")


def brief(at: datetime, now: datetime) -> str:
    """As short as a badge."""
    gap = (at.date() - now.date()).days
    return f"{at:%H:%M}" if gap == 0 else f"{at:%a %H:%M}" if 0 < gap < 7 else f"{at:%-d %b %H:%M}"


def hang(pop: Gtk.Popover, on: Gtk.Widget, by: Gtk.Widget) -> None:
    """Open it at `by`, but as a child of `on`: a chip takes no focus, and then nothing inside the popover could."""
    pop.set_parent(on)
    _ok, place = by.compute_bounds(on)
    spot = Gdk.Rectangle()
    spot.x, spot.y, spot.width, spot.height = int(place.get_x()), int(place.get_y()), int(place.get_width()), int(place.get_height())
    pop.set_pointing_to(spot)
    pop.connect("closed", lambda p: GLib.idle_add(lambda: p.unparent() and False))
    pop.popup()


class Line(Gtk.Box):
    """The task, or one step of its checklist."""

    def __init__(self, whole: "Composer", first: bool = False):
        super().__init__(css_classes=["line", "first" if first else "step"], spacing=8)
        self.whole, self.first = whole, first
        self.at: datetime | None = None
        self.soon = 0               # minutes from now, counted when it is saved
        self.way: dict = {}
        self.ident, self.done = "", False
        if not first:
            self.box = Gtk.Label(label="󰄱", css_classes=["box"])
            self.append(self.box)
        self.text = Gtk.Text(hexpand=True, placeholder_text=whole.hint if first else "A step")
        self.text.connect("changed", lambda *_: whole.read())
        self.text.connect("activate", lambda *_: whole.entered(self))
        self.text.connect("notify::has-focus", lambda *_: self.text.has_focus() and whole.turn_to(self))
        self.append(self.text)
        self.bell = Gtk.Label(css_classes=["glyph"], visible=False)
        self.append(self.bell)
        self.badge = Gtk.Button(css_classes=["when-badge"], valign=Gtk.Align.CENTER, visible=False, can_focus=False, tooltip_text="Take the time away")
        self.badge.connect("clicked", lambda *_: self.put(None))
        self.append(self.badge)
        if not first:
            drop = Gtk.Button(label="󰅖", css_classes=["tool"], valign=Gtk.Align.CENTER, can_focus=False, tooltip_text="Take this step out")
            drop.connect("clicked", lambda *_: whole.drop(self))
            self.append(drop)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.key)
        self.text.add_controller(keys)

    def key(self, _c, key, _code, state) -> bool:
        if key == Gdk.KEY_BackSpace and not self.first and not self.text.get_text():
            self.whole.drop(self)
            return True
        if key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and state & Gdk.ModifierType.CONTROL_MASK:
            self.whole.finish()
            return True
        if key in (Gdk.KEY_Up, Gdk.KEY_Down):
            self.whole.walk(self, -1 if key == Gdk.KEY_Up else 1)
            return True
        return False

    def typed(self) -> tuple[datetime | None, str]:
        """A time written in front of the words counts too: `15:30 call`."""
        words = self.text.get_text().strip()
        day = self.whole.day
        try:
            return self.whole.tools.when(f"{day:%Y-%m-%d} {words}" if day and re.match(r"\d{1,2}:\d\d\b", words) else words, datetime.now())
        except ValueError:
            return None, words

    def meaning(self) -> tuple[datetime | None, str]:
        at, about = self.typed()
        if not at:
            at = datetime.now() + timedelta(minutes=self.soon) if self.soon else self.at
        return at, about

    def put(self, at: datetime | None, soon: int = 0) -> None:
        about = self.typed()[1]
        if about != self.text.get_text().strip():
            self.text.set_text(about)
            self.text.set_position(-1)
        self.at, self.soon = at, soon
        self.whole.read()

    def show(self) -> None:
        now, at = datetime.now(), self.meaning()[0]
        self.badge.set_visible(bool(at))
        if at:
            self.badge.set_label(brief(at, now))
            (self.badge.add_css_class if at < now else self.badge.remove_css_class)("over")
        self.bell.set_visible(bool(self.way.get("alarm")))
        self.bell.set_label("󰀠")


class Composer(Gtk.Box):
    """`save(fields)` gets text, status, day, at, way and steps; `songs()` opens the page with Spotify's songs."""

    def __init__(self, tools, save, songs, day: date | None = None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.tools, self.save, self.from_spotify, self.day = tools, save, songs, day
        self.hint = "15:30 call, or just what to do" if day else "What is there to do?"
        self.status, self.changing = "todo", ""
        self.pick_day = day or date.today()

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, css_classes=["write"])
        self.main = Line(self, True)
        self.go = Gtk.Button(label="󰁝", css_classes=["add"], valign=Gtk.Align.CENTER, sensitive=False, can_focus=False, tooltip_text="Save  (Ctrl Enter)")
        self.go.connect("clicked", lambda *_: self.finish())
        self.main.append(self.go)
        card.append(self.main)
        self.steps = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.roll = Gtk.ScrolledWindow(child=self.steps, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=150, visible=False)
        card.append(self.roll)
        foot = Gtk.Box(spacing=2, margin_top=2)
        self.states = {}
        for name, title in tasks.STATES.items():
            button = Gtk.Button(label=title, css_classes=["state", name], can_focus=False)
            button.connect("clicked", lambda _b, n=name: self.set_status(n))
            self.states[name] = button
            foot.append(button)
        foot.append(Gtk.Box(hexpand=True))
        inside = Gtk.Box(spacing=6)
        inside.append(glyph("󰄲"))
        inside.append(Gtk.Label(label="Add a step"))
        more = Gtk.Button(child=inside, css_classes=["more"], can_focus=False, tooltip_text="A checklist. Each step can have a time and an alarm of its own")
        more.connect("clicked", lambda *_: self.add_step().text.grab_focus())
        foot.append(more)
        card.append(foot)
        self.append(card)

        self.meant = Gtk.Label(css_classes=["meant"], xalign=0, ellipsize=Pango.EllipsizeMode.END)
        self.append(self.meant)
        self.append(self.times())
        self.hows = Gtk.Box(spacing=6)
        self.append(self.hows)
        self.line = self.main
        self.set_status("todo")
        self.show_way()
        self.read()

    # ---- lines
    def lines(self) -> list[Line]:
        out, child = [], self.steps.get_first_child()
        while child:
            out.append(child)
            child = child.get_next_sibling()
        return out

    def add_step(self, after: Line | None = None) -> Line:
        step = Line(self)
        if after and not after.first:
            self.steps.insert_child_after(step, after)
        else:
            self.steps.append(step)
        self.roll.set_visible(True)
        return step

    def drop(self, step: Line) -> None:
        self.walk(step, -1)
        self.steps.remove(step)
        self.roll.set_visible(bool(self.lines()))
        self.read()

    def walk(self, line: Line, by: int) -> None:
        every = [self.main, *self.lines()]
        every[max(0, min(len(every) - 1, every.index(line) + by))].text.grab_focus()

    def entered(self, line: Line) -> None:
        """Enter saves; in a checklist it starts the next step, and saves from an empty one."""
        if line.first or not line.text.get_text().strip():
            self.finish()
        else:
            self.add_step(line).text.grab_focus()

    def turn_to(self, line: Line) -> None:
        self.line = line
        for one in (self.main, *self.lines()):
            (one.add_css_class if one is line else one.remove_css_class)("here")
        self.show_way()
        self.read()

    def set_status(self, name: str) -> None:
        self.status = name
        for one, button in self.states.items():
            (button.add_css_class if one == name else button.remove_css_class)("on")
        self.states["done"].set_visible(bool(self.changing))

    def read(self) -> None:
        if not hasattr(self, "hours"):
            return
        now = datetime.now()
        for one in (self.main, *self.lines()):
            one.show()
        at, about = self.line.meaning()
        self.go.set_sensitive(bool(self.main.meaning()[1] or at and self.line.first))
        (self.meant.add_css_class if at else self.meant.remove_css_class)("good")
        whose = "" if self.line.first else f"Step “{short(about, 22)}”: " if about else "This step: "
        if at:
            self.meant.set_text(f"{whose}{day_of(at, now)} at {at:%H:%M}, {left(at, now)}")
        elif not self.line.first:
            self.meant.set_text(f"{whose}no time of its own")
        elif about:
            self.meant.set_text("A plan for the day, without a time" if self.day else "Without a time it waits in the list and does not remind you")
        else:
            self.meant.set_text("15:30 call   ·   buy milk" if self.day else "20m tea   ·   fri 10:00 bank   ·   or choose a time below")
        if at and not self.day:
            self.pick_day = at.date()
        self.show_times(at)

    # ---- times
    def times(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        soon = Gtk.Box(spacing=6)
        for name, minutes in SOON:
            chip = Gtk.Button(label=name, css_classes=["chip"], can_focus=False)
            chip.connect("clicked", lambda _b, m=minutes: self.line.put(None, m))
            soon.append(chip)
        soon.append(Gtk.Box(hexpand=True))
        inside = Gtk.Box(spacing=5)
        inside.append(glyph("󰥔"))
        inside.append(Gtk.Label(label="Pick"))
        other = Gtk.Button(child=inside, css_classes=["chip"], can_focus=False, tooltip_text="Any time" if self.day else "Any day and time")
        other.connect("clicked", self.pick_time)
        soon.append(other)
        box.append(soon)
        self.days = Gtk.Box(spacing=4, homogeneous=True)
        if not self.day:
            box.append(self.days)
        self.hours = {}
        for pair in (PARTS[:2], PARTS[2:]):
            row = Gtk.Box(spacing=12, homogeneous=True)
            for name, first in pair:
                part = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                part.append(Gtk.Label(label=name, css_classes=["part"], xalign=0))
                six = Gtk.Box(spacing=3, homogeneous=True)
                for hour in range(first, first + 6):
                    button = Gtk.Button(label=f"{hour}:00", css_classes=["hour"], can_focus=False)
                    button.connect("clicked", lambda _b, h=hour: self.line.put(datetime.combine(self.pick_day, datetime.min.time()).replace(hour=h)))
                    self.hours[hour] = button
                    six.append(button)
                part.append(six)
                row.append(part)
            box.append(row)
        return box

    def show_times(self, at: datetime | None) -> None:
        now = datetime.now()
        if not self.day:
            if self.pick_day < now.date() or not at and self.pick_day == now.date() and now.hour == 23:
                self.pick_day = now.date() + timedelta(days=now.hour == 23)
            while child := self.days.get_first_child():
                self.days.remove(child)
            for n in range(7):
                day = now.date() + timedelta(days=n)
                button = Gtk.Button(label="Today" if n == 0 else "Tomorrow" if n == 1 else f"{day:%a} {day.day}", can_focus=False,
                                    css_classes=["weekday-chip"] + ["on"] * (day == self.pick_day))
                button.connect("clicked", lambda _b, d=day: self.turn_day(d))
                self.days.append(button)
        for hour, button in self.hours.items():
            button.set_sensitive(datetime.combine(self.pick_day, datetime.min.time()).replace(hour=hour) > now)
            on = at and at.date() == self.pick_day and (at.hour, at.minute) == (hour, 0) and not self.line.soon
            (button.add_css_class if on else button.remove_css_class)("on")

    def turn_day(self, day: date) -> None:
        """Another day for the time that is there, or for the hour that comes next."""
        self.pick_day = day
        at = self.line.meaning()[0]
        moved = datetime.combine(day, at.time().replace(second=0, microsecond=0)) if at else None
        if moved and moved > datetime.now():
            self.line.put(moved)
        else:
            self.show_times(None)

    def pick_time(self, button: Gtk.Widget) -> None:
        now, line = datetime.now(), self.line
        found = line.meaning()[0]
        start = found or now + timedelta(minutes=65 - now.minute % 5)
        if not found and self.pick_day != now.date():
            start = datetime.combine(self.pick_day, datetime.min.time()).replace(hour=9)

        def done(at: datetime) -> None:
            pop.popdown()
            line.put(at)
            line.text.grab_focus()
        box = timepick.Picker(start, done, lambda at: f"{day_of(at, datetime.now())} at {at:%H:%M}, {left(at, datetime.now())}", self.day)
        pop = Gtk.Popover(child=box, has_arrow=False, position=Gtk.PositionType.BOTTOM, halign=Gtk.Align.END)
        hang(pop, button.get_parent(), button)
        box.hour.grab_focus()

    # ---- how it tells
    def show_way(self) -> None:
        way = self.line.way
        while child := self.hows.get_first_child():
            self.hows.remove(child)

        def chip(sign: str, title: str, on: bool, act, tip: str) -> None:
            inside = Gtk.Box(spacing=6)
            inside.append(glyph(sign))
            inside.append(Gtk.Label(label=title, ellipsize=Pango.EllipsizeMode.END, max_width_chars=26))
            button = Gtk.Button(child=inside, css_classes=["chip"] + (["on"] if on else []), can_focus=False, tooltip_text=tip)
            button.connect("clicked", lambda b: act(b))
            self.hows.append(button)
        alarm, stay = way.get("alarm", False), way.get("stay", True)
        chip("󰀠", "Alarm", alarm, lambda _b: self.set_way(alarm=not alarm), "Rings until it is stopped, also in Do Not Disturb")
        if alarm:
            sound = way.get("sound") or {}
            chip("󰎈", sound.get("title") or "Bell", bool(sound), self.sounds, "What it plays")
        else:
            chip("󰐃" if stay else "󰤱", "Stays until answered" if stay else "Goes away by itself", False,
                 lambda _b: self.set_way(stay=not stay), "How long the card is on the screen")

    def set_way(self, **what) -> None:
        way = self.line.way | what
        if what.get("alarm") and "sound" not in way and (last := self.tools.how("last-sound")):
            way["sound"] = last
        self.line.way = {k: v for k, v in way.items() if (k, v) not in (("alarm", False), ("stay", True)) and (v or k == "stay")}
        self.show_way()
        self.read()

    def set_sound(self, sound: dict) -> None:
        folder = self.tools.STATE / "reminders-how"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "last-sound").write_text(json.dumps(sound, ensure_ascii=False))
        self.set_way(sound=sound)

    def sounds(self, button: Gtk.Widget) -> None:
        """Bell, the song that plays now, one from Spotify, or a file."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_size_request(270, -1)
        pop = Gtk.Popover(child=box, has_arrow=False)

        def take(sound: dict) -> None:
            pop.popdown()
            self.set_sound(sound)
        box.append(pick("󰂞", "Bell", lambda: take({}), on=not self.line.way.get("sound")))
        track, name, _plays = song()
        if track:
            box.append(pick("󰓇", short(name), lambda: take({"uri": track, "title": name})))
        if shutil.which("spotify"):
            box.append(pick("󰍉", "Choose from Spotify", lambda: (pop.popdown(), self.from_spotify())))
        box.append(pick("󰈣", "A music file", lambda: (pop.popdown(), self.file())))
        hang(pop, self.hows, button)

    def file(self) -> None:
        kinds = Gtk.FileFilter(name="Music")
        kinds.add_mime_type("audio/*")
        dialog = Gtk.FileDialog(title="Alarm sound", default_filter=kinds)

        def chosen(dialog, answer) -> None:
            try:
                path = dialog.open_finish(answer).get_path()
            except GLib.Error:
                return
            self.set_sound({"file": path, "title": Path(path).stem})
        dialog.open(self.get_root(), None, chosen)

    # ---- all of it
    def empty(self) -> bool:
        return not (self.main.text.get_text() or self.main.at or self.main.soon or self.lines() or self.changing)

    def clear(self) -> None:
        self.changing = ""
        for step in self.lines():
            self.steps.remove(step)
        self.roll.set_visible(False)
        self.main.way, self.main.at, self.main.soon = {}, None, 0
        self.main.text.set_text("")
        self.pick_day = self.day or date.today()
        self.set_status("todo")
        self.main.text.grab_focus()
        self.turn_to(self.main)

    def load(self, task: dict) -> None:
        self.clear()
        self.changing = task["id"]
        for one, line in [(task, self.main)] + [(s, self.add_step()) for s in task["steps"]]:
            line.at, line.way, line.ident, line.done = tasks.due(one), dict(one["way"]), one["id"], one.get("done", False)
            line.text.set_text(one["text"])
            if line.done:
                line.box.set_label("󰄲")
        self.set_status(task["status"])
        self.turn_to(self.main)
        self.main.text.set_position(-1)

    def finish(self) -> None:
        if not self.go.get_sensitive():
            return
        at, about = self.main.meaning()
        steps = []
        for line in self.lines():
            when, words = line.meaning()
            if words:
                steps.append(tasks.step(words, when, line.way, line.done) | ({"id": line.ident} if line.ident else {}))
        fields = {"text": about or "Time is up", "status": self.status, "at": at.strftime(tasks.FORMAT) if at else "", "way": self.main.way, "steps": steps,
                  "day": self.day.isoformat() if self.day and not at else ""}
        ident = self.changing
        self.clear()
        self.save(ident, fields)
