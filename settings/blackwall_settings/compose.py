"""Writing a task: its words, a state, a checklist, and for each line a time and an alarm.

Every line works the same way. The one that has the cursor is the one the time and
the alarm below belong to. The picker is always there: choosing in it gives the line a time.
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

ART = Path(__file__).resolve().parents[1] / "icons/hicolor/scalable/apps"


def art(name: str, size: int) -> Gtk.Image:
    """One of the rice's own pictures."""
    return Gtk.Image(file=str(ART / f"blackwall-{name}.svg"), pixel_size=size, valign=Gtk.Align.CENTER)


def css(t) -> str:
    states = {"todo": (t.muted, t.sunken), "doing": (t.accent, t.accent_lo), "waiting": (t.warn, t.warn_hi), "done": (t.good, t.good.alpha(18))}
    return f"""
.write {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: 18px; padding: 6px 8px;
          box-shadow: inset 0 0 0 1px {t.edge.css}; transition: box-shadow 200ms {EASE}; }}
.write:focus-within {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.write text {{ min-height: 30px; }}
.head-title {{ font-size: {t.size(18)}; font-weight: 700; }}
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
.state {{ border: none; box-shadow: none; border-radius: 999px; padding: 3px 10px; min-height: 0; font-size: {t.size(12)}; font-weight: 600;
          background: transparent; color: {t.faint.css}; transition: background 180ms {EASE}, color 180ms; }}
.state:hover {{ background: {t.hover.css}; }}
{"".join(f".state.{name}.on {{ color: {fg.css}; background: {bg.css}; }}" for name, (fg, bg) in states.items())}
.block {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: 18px; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.setting {{ padding: 10px 14px; min-height: 30px; }}
.block > .setting + .setting {{ box-shadow: inset 0 1px 0 {t.edge.css}; }}
.setting .about {{ font-size: {t.size(14)}; }}
.setting .at.good {{ color: {t.accent.css}; font-weight: 600; }}
.setting .at.over {{ color: {t.bad.css}; font-weight: 600; }}
.block .when {{ padding: 0 14px 14px 14px; }}
.save {{ background: {t.accent.css}; color: {t.on_accent.css}; border: none; box-shadow: none; border-radius: 14px; padding: 9px; min-height: 0; font-weight: 700;
         font-size: {t.size(15)}; transition: opacity 200ms {EASE}; }}
.save:hover {{ opacity: 0.88; }}
.save:disabled {{ opacity: 0.3; }}
switch {{ background: {t.sunken_deep.css}; border: none; border-radius: 999px; min-width: 42px; min-height: 22px; box-shadow: inset 0 0 0 1px {t.edge.css};
          transition: background 220ms {EASE}; }}
switch:checked {{ background: {t.accent.css}; }}
switch slider {{ background: {t.fg.css}; border: none; box-shadow: none; border-radius: 999px; min-width: 18px; min-height: 18px; margin: 2px; }}
switch image {{ color: transparent; }}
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
        self.bell = art("bell", 18)
        self.bell.set_visible(False)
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
        return at or self.at, about

    def put(self, at: datetime | None) -> None:
        about = self.typed()[1]
        if about != self.text.get_text().strip():
            self.text.set_text(about)
            self.text.set_position(-1)
        self.at = at
        self.whole.read()

    def show(self) -> None:
        now, at = datetime.now(), self.meaning()[0]
        self.badge.set_visible(bool(at))
        if at:
            self.badge.set_label(brief(at, now))
            (self.badge.add_css_class if at < now else self.badge.remove_css_class)("over")
        self.bell.set_visible(bool(self.way.get("alarm")))


class Composer(Gtk.Box):
    """`save(fields)` gets text, status, day, at, way and steps; `songs()` opens the page with Spotify's songs."""

    def __init__(self, tools, save, songs, day: date | None = None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.tools, self.save, self.from_spotify, self.day = tools, save, songs, day
        self.hint = "What is there to do?"
        self.status, self.changing, self.quiet = "todo", "", True

        head = Gtk.Box(spacing=11)
        head.append(art("reminders", 28))
        self.title = Gtk.Label(css_classes=["head-title"], xalign=0, hexpand=True)
        head.append(self.title)
        self.cancel = Gtk.Button(label="Cancel", css_classes=["more"], can_focus=False, visible=False, tooltip_text="Forget what is written here  (Esc)")
        self.cancel.connect("clicked", lambda *_: self.clear())
        head.append(self.cancel)
        self.append(head)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, css_classes=["write"])
        self.main = Line(self, True)
        card.append(self.main)
        self.steps = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.roll = Gtk.ScrolledWindow(child=self.steps, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=114, visible=False)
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

        when = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["block"])
        self.timed = Gtk.Switch(valign=Gtk.Align.CENTER, can_focus=False)
        self.timed.connect("notify::active", lambda *_: self.quiet or self.line.put(self.picker.chosen() if self.timed.get_active() else None))
        row, self.whose, self.meant = self.setting("clock", "", self.timed)
        when.append(row)
        self.picker = timepick.Picker(tools, lambda at: self.line.put(at), self.finish, day)
        when.append(self.picker)
        self.append(when)

        self.hows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["block"])
        self.append(self.hows)
        self.way_rows()
        self.go = Gtk.Button(css_classes=["save"], sensitive=False, can_focus=False, tooltip_text="Ctrl Enter")
        self.go.connect("clicked", lambda *_: self.finish())
        self.append(self.go)
        self.line, self.quiet = self.main, False
        self.set_status("todo")
        self.show_way()
        self.read()

    @staticmethod
    def setting(picture: str, title: str, end: Gtk.Widget, about: str = "") -> tuple[Gtk.Box, Gtk.Label, Gtk.Label]:
        """A row as in the Settings: a picture, what it is, and its control."""
        row = Gtk.Box(spacing=12, css_classes=["setting"])
        row.append(art(picture, 28))
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, hexpand=True, valign=Gtk.Align.CENTER)
        # They take the room there is and ask for none: no choice may change the width of the window.
        name, hint = (Gtk.Label(label=text, css_classes=[style], xalign=0, ellipsize=Pango.EllipsizeMode.END, width_chars=1, max_width_chars=1, hexpand=True)
                      for text, style in ((title, "about"), (about, "at")))
        words.append(name)
        words.append(hint)
        row.append(words)
        row.append(end)
        return row, name, hint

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
        self.fit()
        return step

    def fit(self) -> None:
        """Three steps are always in view, more of them scroll."""
        many = len(self.lines())
        self.roll.set_visible(bool(many))
        self.roll.set_min_content_height(min(many, 3) * 38)

    def drop(self, step: Line) -> None:
        self.walk(step, -1)
        self.steps.remove(step)
        self.fit()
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
        if line is not self.line:
            self.picker.forget()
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
        """Everything that follows from what is written and chosen."""
        if self.quiet:
            return
        now, line = datetime.now(), self.line
        for one in (self.main, *self.lines()):
            one.show()
        at, about = line.meaning()
        self.title.set_label("Change it" if self.changing else "New for this day" if self.day else "New reminder")
        self.cancel.set_visible(not self.empty())
        self.whose.set_label("Time" if line.first else f"Time of “{short(about, 24)}”" if about else "Time of this step")
        over = bool(at and at <= now)
        for style, on in (("good", at and not over), ("over", over)):
            (self.meant.add_css_class if on else self.meant.remove_css_class)(style)
        self.meant.set_label(f"{day_of(at, now)} at {at:%H:%M}, " + ("already over" if over else left(at, now)) if at else
                             "None. It waits in the list" if line.first else "None of its own")
        self.quiet = True
        self.timed.set_active(bool(at))
        self.quiet = False
        self.picker.put(at or self.proposal(now), bool(at))
        if line.typed()[0]:
            self.picker.forget()
        every = [self.main.meaning(), *(step.meaning() for step in self.lines())]
        self.go.set_sensitive(bool(every[0][1] or every[0][0]) and (bool(self.changing) or not any(when and when <= now for when, _about in every)))
        self.go.set_label("Save" if self.changing else "Add, and remind me" if any(when for when, _about in every) else "Add to the list")

    def proposal(self, now: datetime) -> datetime:
        """What the picker shows before anything is chosen."""
        if self.day and self.day != now.date():
            return datetime.combine(self.day, datetime.min.time()).replace(hour=9)
        soon = now.replace(second=0, microsecond=0) + timedelta(minutes=65 - now.minute % 5)
        return soon if not self.day or soon.date() == self.day else now.replace(hour=23, minute=59, second=0, microsecond=0)

    # ---- how it tells
    def way_rows(self) -> None:
        """Made once: a row that is replaced while it is being clicked loses the click."""
        def turn(key: str) -> Gtk.Switch:
            switch = Gtk.Switch(valign=Gtk.Align.CENTER, can_focus=False)
            switch.connect("notify::active", lambda w, _p: self.showing or self.set_way(**{key: w.get_active()}))
            return switch
        self.showing = True
        self.alarm, self.stay = turn("alarm"), turn("stay")
        button = Gtk.Button(label="Choose", css_classes=["chip"], valign=Gtk.Align.CENTER, can_focus=False)
        button.connect("clicked", self.sounds)
        self.stays, _name, self.stay_hint = self.setting("panels", "Stay on the screen", self.stay)
        sound, _name, self.sound_name = self.setting("music", "Sound of the alarm", button)
        for row in (self.setting("bell", "Alarm", self.alarm, "Rings until stopped, also in Do Not Disturb")[0], sound, self.stays):
            self.hows.append(row)

    def show_way(self) -> None:
        way, self.showing = self.line.way, True
        alarm, stay = bool(way.get("alarm")), way.get("stay", True)
        self.alarm.set_active(alarm)
        self.stay.set_active(stay)
        self.showing = False
        self.sound_name.set_label((way.get("sound") or {}).get("title") or "Bell")
        self.stay_hint.set_label("Until it is answered" if stay else "The card goes away by itself")
        self.stays.set_visible(not alarm)           # an alarm always stays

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
        self.set_way(sound=sound, alarm=True)            # nobody chooses a sound for silence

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
        return not (self.main.text.get_text() or self.main.at or self.lines() or self.changing)

    def clear(self) -> None:
        self.changing = ""
        for step in self.lines():
            self.steps.remove(step)
        self.fit()
        self.main.way, self.main.at = {}, None
        self.main.text.set_text("")
        self.picker.fixed = self.day
        self.picker.forget()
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
