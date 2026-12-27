"""Reminders: write one down in a line, see what is coming, take one back."""
from __future__ import annotations

import os
import json
import re
import subprocess
import sys
import threading
import time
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

from .due import said, spotify_uri  # noqa: E402
from .kit import EASE, glide, glyph, menu_css, pick  # noqa: E402
from . import timepick  # noqa: E402

_loader = SourceFileLoader("blackwall_tools", str(Path(__file__).resolve().parents[2] / "scripts/blackwall-tools"))
T = module_from_spec(spec_from_loader(_loader.name, _loader))
_loader.exec_module(T)

QUICK = [("10 min", "10m"), ("30 min", "30m"), ("1 hour", "1h"), ("Tonight", "20:00"), ("Tomorrow", "tomorrow 9:00")]
HOURS = [("9:00", "9:00"), ("12:00", "12:00"), ("15:00", "15:00"), ("18:00", "18:00"), ("21:00", "21:00")]
COLOURS = ("#ff9f0a", "#0a84ff", "#ff453a", "#30d158", "#bf5af2", "#64d2ff")


def css(t) -> str:
    return f"""
* {{ outline: none; }}
window {{ background: linear-gradient(158deg, {t.bg.alpha(38).css}, {t.bg.alpha(54).css}); color: {t.fg.css};
          font-family: {t.font_ui}; font-size: {t.size(14)}; box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 1px 0 {t.rim_top.css}; }}
.all {{ padding: 24px 24px 10px 24px; }}
.title {{ font-size: {t.size(28)}; font-weight: 700; }}
.count {{ font-size: {t.size(28)}; font-weight: 300; color: {t.accent.css}; }}
.write {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: 18px; padding: 6px 8px 6px 16px;
          box-shadow: inset 0 0 0 1px {t.edge.css}; transition: box-shadow 200ms {EASE}; }}
.write:focus-within {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.write text {{ font-size: {t.size(16)}; min-height: 32px; }}
.write placeholder {{ color: {t.faint.css}; }}
.add {{ font-family: {t.font_icon}; font-size: {t.size(17)}; border: none; box-shadow: none; border-radius: 999px; min-width: 32px; min-height: 32px; padding: 0;
        background: {t.accent.css}; color: {t.on_accent.css}; transition: opacity 200ms, transform 200ms {EASE}; }}
.add:disabled {{ opacity: 0.25; transform: scale(0.86); }}
.meant {{ font-size: {t.size(13)}; color: {t.muted.css}; margin: 0 6px; }}
.meant.good {{ color: {t.accent.css}; font-weight: 600; }}
.chip {{ background: {t.sunken.css}; color: {t.fg.css}; border: none; border-radius: 999px; padding: 5px 11px; min-height: 0; font-size: {t.size(13)};
         font-weight: 500; box-shadow: inset 0 0 0 1px {t.edge.css}; transition: background 180ms {EASE}; }}
.chip:hover {{ background: {t.accent_lo.css}; }}
.chip .glyph {{ font-size: {t.size(14)}; color: inherit; }}
.chip.on {{ background: {t.accent_lo.css}; color: {t.accent.css}; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.glyph {{ font-family: {t.font_icon}; }}
{menu_css(t)}
{timepick.css(t)}
.day {{ font-size: {t.size(14)}; font-weight: 700; color: {t.accent.css}; margin: 14px 4px 6px 4px; }}
.card {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: 18px; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.row {{ padding: 11px 10px 11px 14px; }}
.row + .row {{ box-shadow: inset 0 1px 0 {t.edge.css}; }}
.ring {{ background: transparent; border: none; box-shadow: none; padding: 0; min-width: 24px; min-height: 24px; border-radius: 999px; }}
.about {{ font-size: {t.size(15)}; font-weight: 500; }}
.about.done {{ color: {t.faint.css}; text-decoration: line-through; }}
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


def song() -> tuple[str, str, bool]:
    """What Spotify has open: its URI, title with artist, and whether it plays. An advert has no URI."""
    line = said("playerctl", "-p", "spotify", "metadata", "--format", "{{mpris:trackid}}\t{{title}}, {{artist}}\t{{status}}")
    track, name, state = (line.split("\t") + ["", "", ""])[:3]
    return spotify_uri(track.replace("/com/", "").replace("/", ":")), name, state == "Playing"


def coming() -> list[tuple[datetime, str, str]]:
    """(when, about, file name), the next one first."""
    out = []
    for note in (T.STATE / "reminders").glob("blackwall-remind-*"):
        try:
            out.append((datetime.strptime(note.name.split("-")[2], "%Y%m%d%H%M"), note.read_text(), note.name))
        except (OSError, ValueError, IndexError):
            continue
    return sorted(out)


def short(text: str, many: int = 30) -> str:
    return text if len(text) <= many else text[:many - 1].rstrip() + "…"


CAL = Path(__file__).resolve().parents[2] / "scripts/blackwall-cal"
BESIDE = "Reminders beside the calendar"        # the title hypr/lua/rules.lua places it by


def cal(*args) -> str:
    return subprocess.run([CAL, *args], capture_output=True, text=True, timeout=5).stdout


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
    """All reminders, or one day of the calendar with its plans (things without a time)."""

    def __init__(self, app, day: date | None = None):
        super().__init__(application=app, title=BESIDE if day else "Reminders", default_width=440 if day else 500,
                         default_height=560 if day else 620, decorated=False)
        self.day = day
        self.shown = None
        self.taken = None           # puts back what was removed last
        self.gone: set[str] = set()
        self.waiting = None         # what Spotify had open when a song was asked for
        self.changing = ""          # the reminder being rewritten; it stays until the new one is saved
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, css_classes=["all"])

        head = Gtk.Box()
        self.name = Gtk.Label(label="Reminders", css_classes=["title"], xalign=0, hexpand=True)
        head.append(self.name)
        self.count = Gtk.Label(css_classes=["count"])
        head.append(self.count)
        page.append(head)

        write = Gtk.Box(css_classes=["write"], spacing=8, margin_top=6)
        self.text = Gtk.Text(placeholder_text="15:30 call, or just what to do" if day else "20m tea", hexpand=True)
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
        for name, words in HOURS if day else QUICK:
            chip = Gtk.Button(label=name, css_classes=["chip"], can_focus=False)
            chip.connect("clicked", lambda _b, w=words: self.time(w))
            chips.append(chip)
        inside = Gtk.Box(spacing=5)
        inside.append(glyph("󰥔"))
        inside.append(Gtk.Label(label="Pick"))
        other = Gtk.Button(child=inside, css_classes=["chip"], can_focus=False, tooltip_text="Any time" if day else "Any day and time")
        other.connect("clicked", self.pick_time)
        chips.append(other)
        page.append(chips)
        self.way: dict = {}         # what it does when it is due; {} is a card that stays
        self.hows = Gtk.Box(spacing=6)
        page.append(self.hows)
        self.show_way()

        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_bottom=14)
        scroller = Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        glide(scroller)
        none = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, valign=Gtk.Align.CENTER, css_classes=["none"])
        none.append(Gtk.Label(label="󰂚", css_classes=["glyph"]))
        none.append(Gtk.Label(label="Nothing on this day" if day else "Nothing to come", css_classes=["big"]))
        none.append(Gtk.Label(label="With a time it reminds you, without one it is a plan" if day else "Write a time and what it is about", css_classes=["at"]))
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
        self.connect("notify::is-active", lambda *_: self.back())
        self.connect("close-request", lambda *_: setattr(self, "waiting", None))
        self.read()
        self.draw()
        GLib.timeout_add_seconds(5, self.draw)
        self.text.grab_focus()

    def show_day(self, day: date) -> None:
        self.day, self.shown, self.changing = day, None, ""
        self.text.set_text("")
        self.read()
        self.draw()

    def key(self, _c, key, _code, state) -> bool:
        if key == Gdk.KEY_Escape:
            self.changing = ""
            self.text.set_text("") if self.text.get_text() else self.close()
            return True
        if key == Gdk.KEY_z and state & Gdk.ModifierType.CONTROL_MASK and self.taken and not self.text.get_text():
            self.undo()
            return True
        return False

    # ---- how it tells ----------------------------------------------------
    def show_way(self) -> None:
        while child := self.hows.get_first_child():
            self.hows.remove(child)

        def chip(sign: str, title: str, on: bool, act, tip: str) -> None:
            inside = Gtk.Box(spacing=6)
            inside.append(glyph(sign))
            inside.append(Gtk.Label(label=title, ellipsize=Pango.EllipsizeMode.END, max_width_chars=20))
            button = Gtk.Button(child=inside, css_classes=["chip"] + (["on"] if on else []), can_focus=False, tooltip_text=tip)
            button.connect("clicked", lambda b: act(b))
            self.hows.append(button)
        alarm, stay = self.way.get("alarm", False), self.way.get("stay", True)
        chip("󰀠", "Alarm", alarm, lambda _b: self.set_way(alarm=not alarm), "Rings until it is stopped, also in Do Not Disturb")
        if alarm:
            sound = self.way.get("sound") or {}
            chip("󰎈", sound.get("title") or "Bell", bool(sound), self.sounds, "What it plays")
            if self.waiting:
                chip("󰓇", "Play a song there", True, lambda _b: self.stop_waiting(), "The song you play in Spotify is taken. Click to leave it")
        else:
            chip("󰐃" if stay else "󰤱", "Stays until answered" if stay else "Goes away by itself", False,
                 lambda _b: self.set_way(stay=not stay), "How long the card is on the screen")

    def set_way(self, **what) -> None:
        self.way |= what
        if what.get("alarm") and "sound" not in self.way and (last := T.how("last-sound")):
            self.way["sound"] = last
        self.way = {k: v for k, v in self.way.items() if (k, v) not in (("alarm", False), ("stay", True)) and (v or k == "stay")}
        self.show_way()

    def set_sound(self, sound: dict) -> None:
        folder = T.STATE / "reminders-how"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "last-sound").write_text(json.dumps(sound, ensure_ascii=False))
        self.set_way(sound=sound)

    def sounds(self, button: Gtk.Widget) -> None:
        """Bell, the song that plays now, a copied Spotify link, or a file."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_size_request(270, -1)
        pop = Gtk.Popover(child=box, has_arrow=False)
        pop.set_parent(self.hows)
        ok, place = button.compute_bounds(self.hows)
        spot = Gdk.Rectangle()
        spot.x, spot.y, spot.width, spot.height = int(place.get_x()), int(place.get_y()), int(place.get_width()), int(place.get_height())
        pop.set_pointing_to(spot)
        pop.connect("closed", lambda p: GLib.idle_add(lambda: p.unparent() and False))

        def take(sound: dict) -> None:
            pop.popdown()
            self.set_sound(sound)
        box.append(pick("󰂞", "Bell", lambda: take({}), on=not self.way.get("sound")))
        track, name, _plays = song()
        if track:
            box.append(pick("󰓇", short(name), lambda: take({"uri": track, "title": name})))

        def copied(clip, answer) -> None:
            try:
                text = clip.read_text_finish(answer) or ""
            except GLib.Error:
                return
            if (link := spotify_uri(text)) and link != track:
                box.insert_child_after(pick("󰆒", "The copied Spotify link", lambda: take({"uri": link, "title": "Spotify"})), box.get_first_child())
        self.get_clipboard().read_text_async(None, copied)
        box.append(pick("󰍉", "Another song in Spotify" if track else "Choose a song in Spotify", lambda: (pop.popdown(), self.from_spotify())))
        box.append(pick("󰈣", "A music file", lambda: (pop.popdown(), self.file())))
        pop.popup()

    def from_spotify(self) -> None:
        """Go to Spotify and take the song that is played there."""
        track, _name, plays = song()
        self.waiting = this = {"had": track if plays else "", "got": "", "clip": "", "left": False}

        def before(clip, answer) -> None:
            try:
                this["clip"] = spotify_uri(clip.read_text_finish(answer) or "")
            except GLib.Error:
                pass
        self.get_clipboard().read_text_async(None, before)
        self.show_way()
        subprocess.Popen(["hyprctl", "dispatch", 'hl.dsp.focus({ window = "class:^(Spotify|spotify)$" })' if track or said("pgrep", "-x", "spotify")
                          else 'hl.dsp.exec_cmd("spotify")'], stdout=subprocess.DEVNULL)
        T.tell("Play a song in Spotify", "It becomes the sound of the alarm", "-t", "6000")
        until = GLib.get_monotonic_time() + 600_000_000

        def listen() -> None:
            while self.waiting is this and GLib.get_monotonic_time() < until:
                track, name, plays = song()
                if plays and track and track not in (this["had"], this["got"]):
                    this["had"], this["got"] = "", track        # now the first one may be chosen as well
                    GLib.idle_add(lambda t=track, n=name: self.heard(this, t, n) and False)
                time.sleep(0.8)
            GLib.idle_add(lambda: self.waiting is this and self.stop_waiting() and False)
        threading.Thread(target=listen, daemon=True).start()

    def heard(self, this: dict, track: str, name: str) -> None:
        """Another song after this one is taken as well, until the owner is back here."""
        if self.waiting is this:
            self.set_sound({"uri": track, "title": name})
            T.tell(f"“{short(name, 40)}”", "is the sound of the alarm. Play another one to change it", "-t", "5000",
                   "-h", "string:x-canonical-private-synchronous:alarm-sound")

    def stop_waiting(self) -> None:
        self.waiting = None
        self.show_way()

    def back(self) -> None:
        """Back from Spotify: with a song it is done; a link copied there counts too."""
        this = self.waiting
        if this and not self.is_active():
            this["left"] = True
        if not this or not self.is_active() or not this["left"]:
            return
        if this["got"]:
            self.stop_waiting()
            return

        def copied(clip, answer) -> None:
            try:
                link = spotify_uri(clip.read_text_finish(answer) or "")
            except GLib.Error:
                return
            if link and self.waiting is this and link != this["clip"]:
                self.waiting = None
                self.set_sound({"uri": link, "title": "Spotify link"})
        self.get_clipboard().read_text_async(None, copied)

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
        dialog.open(self, None, chosen)

    # ---- writing ---------------------------------------------------------
    def words(self) -> str:
        """What was written, with the day put in front when the window is about one."""
        words = self.text.get_text().strip()
        return f"{self.day:%Y-%m-%d} {words}" if self.day and re.match(r"\d{1,2}[:.]\d\d\b", words) else words

    def understood(self):
        try:
            return T.when(self.words(), datetime.now())
        except ValueError:
            return None

    def read(self) -> None:
        found, typed = self.understood(), self.text.get_text().strip()
        self.go.set_sensitive(bool(found or self.day and typed))
        (self.meant.add_css_class if found else self.meant.remove_css_class)("good")
        if found:
            now = datetime.now()
            self.meant.set_text(f"{day_of(found[0], now)} at {found[0]:%H:%M}, {left(found[0], now)}")
        elif typed and self.day:
            self.meant.set_text("A plan for the day. Put a time first to be reminded: 15:30")
        elif self.day:
            self.meant.set_text("15:30 call   ·   buy milk")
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

    def pick_time(self, button: Gtk.Widget) -> None:
        found, now = self.understood(), datetime.now()
        start = found[0] if found else now + timedelta(minutes=65 - now.minute % 5)
        if self.day and not found:
            start = datetime.combine(self.day, start.time() if self.day == now.date() else datetime.min.replace(hour=9).time())

        def done(at: datetime) -> None:
            pop.popdown()
            gap = (at.date() - now.date()).days
            day = "" if self.day or not gap else "tomorrow " if gap == 1 else f"{at:%Y-%m-%d} "
            self.time(f"{day}{at:%H:%M}")
        box = timepick.Picker(start, done, lambda at: f"{day_of(at, datetime.now())} at {at:%H:%M}, {left(at, datetime.now())}", self.day)
        pop = Gtk.Popover(child=box, has_arrow=False, position=Gtk.PositionType.BOTTOM, halign=Gtk.Align.END)
        # Not on the button: it takes no focus, and then nothing inside it can either.
        row = button.get_parent()
        pop.set_parent(row)
        _ok, place = button.compute_bounds(row)
        spot = Gdk.Rectangle()
        spot.x, spot.y, spot.width, spot.height = int(place.get_x()), int(place.get_y()), int(place.get_width()), int(place.get_height())
        pop.set_pointing_to(spot)
        pop.connect("closed", lambda p: GLib.idle_add(lambda: p.unparent() and False))
        pop.popup()
        box.hour.grab_focus()

    def add(self) -> None:
        typed = self.text.get_text().strip()
        if self.day and typed and not self.understood():
            self.text.set_text("")
            iso = self.day.isoformat()
            return self.work(lambda: cal("add", iso, typed))
        if self.understood():
            old, self.changing = self.changing, ""
            words = self.words()
            self.text.set_text("")
            way, self.way = self.way, {}
            self.show_way()
            self.work(lambda: (T.set_reminder(words, way), old and T.drop(old)))

    def work(self, act) -> None:
        """systemd takes a moment for each timer; the window does not wait for it."""
        def run():
            try:
                act()
            except (OSError, ValueError, SystemExit) as why:
                T.tell("Reminder", str(why))
            GLib.idle_add(lambda: self.draw() and False)
            if self.day:        # the dots in the calendar beside it
                subprocess.run([CAL.with_name("blackwall-cal-ui"), "again"], timeout=5)
        threading.Thread(target=run, daemon=False).start()

    def take(self, at: datetime, about: str, name: str) -> None:
        self.gone.add(name)
        words, way = f"{at:%Y-%m-%d %H:%M} {about}", T.how(name)
        self.work(lambda: T.drop(name))
        self.offer(about, lambda: at > datetime.now() and T.set_reminder(words, way))

    def take_plan(self, about: str, index: int, done: bool) -> None:
        iso = self.day.isoformat()

        def again() -> None:
            cal("add", iso, about)
            if done:
                cal("toggle", iso, str(len(json.loads(cal("items", iso) or "[]")) - 1))
        self.work(lambda: cal("remove", iso, str(index)))
        self.offer(about, again)

    def offer(self, about: str, again) -> None:
        """Say what is gone, and keep the way back for a moment."""
        self.taken = again
        self.said.set_text(f"“{about[:28]}{'…' if len(about) > 28 else ''}” removed")
        self.toast.set_reveal_child(True)
        this = again
        GLib.timeout_add_seconds(6, lambda: self.taken is this and self.toast.set_reveal_child(False) and False)
        self.draw()

    def undo(self) -> None:
        if self.taken:
            self.work(self.taken)
        self.taken = None
        self.toast.set_reveal_child(False)
        self.draw()

    def later(self, about: str, name: str, words: str) -> None:
        self.work(lambda: (T.set_reminder(f"{words} {about}", T.how(name)), T.drop(name)))

    # ---- the list --------------------------------------------------------
    def draw(self) -> bool:
        now = datetime.now()
        found = [one for one in coming() if one[2] not in self.gone and (not self.day or one[0].date() == self.day)]
        shown = [(at, about, name, left(at, now)) for at, about, name in found]
        plans = json.loads(cal("items", self.day.isoformat()) or "[]") if self.day else []
        if self.day:
            self.name.set_text(f"{self.day:%A} {self.day.day}")
            shown += [(None, one["text"], one["i"], one["done"]) for one in plans]
        if shown != self.shown:
            self.shown = shown
            while child := self.list.get_first_child():
                self.list.remove(child)
            card, day = None, ""
            for at, about, name, rest in shown:
                if at is None:
                    if day != "Plans":
                        day = "Plans"
                        self.list.append(Gtk.Label(label="Plans", css_classes=["day"], xalign=0))
                        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"])
                        self.list.append(card)
                    card.append(self.plan(about, name, rest))
                    continue
                if day_of(at, now) != day:
                    day = day_of(at, now)
                    self.list.append(Gtk.Label(label="Reminders" if self.day else day, css_classes=["day"], xalign=0))
                    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"])
                    self.list.append(card)
                card.append(self.row(at, about, name, rest))
            self.count.set_text(str(len(shown)) if shown else "")
            self.stack.set_visible_child_name("list" if shown else "none")
        return True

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
        iso = self.day.isoformat()
        row = Gtk.Box(css_classes=["row"], spacing=12)
        row.append(self.ring(about, "Not done" if done else "Done", lambda: self.work(lambda: cal("toggle", iso, str(index))), done))
        row.append(Gtk.Label(label=about, css_classes=["about", "done"] if done else ["about"], xalign=0, hexpand=True, wrap=True,
                             wrap_mode=Pango.WrapMode.WORD_CHAR))
        drop = Gtk.Button(label="󰅖", css_classes=["tool"], valign=Gtk.Align.CENTER, tooltip_text="Take it off the list", can_focus=False)
        drop.connect("clicked", lambda *_: self.take_plan(about, index, done))
        row.append(drop)
        self.menu(row, [("󰄬", "Not done" if done else "Done", lambda: self.work(lambda: cal("toggle", iso, str(index)))),
                        ("󰩹", "Remove", lambda: self.take_plan(about, index, done))])
        return row

    def row(self, at, about, name, rest) -> Gtk.Widget:
        row = Gtk.Box(css_classes=["row"], spacing=12)
        row.append(self.ring(about, "Done, do not remind me", lambda: self.take(at, about, name)))
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, spacing=1)
        text.append(Gtk.Label(label=about, css_classes=["about"], xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR))
        text.append(Gtk.Label(label=f"{at:%H:%M}  ·  {rest}" + ("  ·  alarm" if T.how(name).get("alarm") else ""), css_classes=["at"], xalign=0))
        row.append(text)
        does = [("󰒲", "Ten minutes later", lambda: self.later(about, name, f"{at + timedelta(minutes=10):%Y-%m-%d %H:%M}")),
                ("󰏫", "Change it", lambda: self.change(at, about, name)),
                ("󰅖", "Remove", lambda: self.take(at, about, name))]
        self.menu(row, does)
        for sign, tip, act in does:
            button = Gtk.Button(label=sign, css_classes=["tool"], valign=Gtk.Align.CENTER, tooltip_text=tip, can_focus=False)
            button.connect("clicked", lambda _b, a=act: a())
            row.append(button)
        return row

    def menu(self, row: Gtk.Widget, does: list) -> None:
        """The same things by right click."""
        def show(_g, _n, x, y) -> None:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            box.set_size_request(190, -1)
            # It hangs on the page: the row is drawn again while the menu is open.
            page = self.stack
            pop = Gtk.Popover(child=box, has_arrow=False, halign=Gtk.Align.START)
            pop.set_parent(page)
            ok, place = row.compute_bounds(page)
            spot = Gdk.Rectangle()
            spot.x, spot.y, spot.width, spot.height = int(place.get_x() + x) + 10, int(place.get_y() + y), 1, 6
            pop.set_pointing_to(spot)
            pop.connect("closed", lambda p: GLib.idle_add(lambda: p.unparent() and False))
            for sign, title, act in does:
                box.append(pick(sign, title, lambda a=act: (pop.popdown(), a())))
            pop.popup()
        right = Gtk.GestureClick(button=3)
        right.connect("pressed", show)
        row.add_controller(right)

    def change(self, at, about, name) -> None:
        day = "" if at.date() == datetime.now().date() else f"{at:%Y-%m-%d} "
        self.changing = name
        self.way = T.how(name)
        self.show_way()
        self.text.set_text(f"{day}{at:%H:%M} {about}")
        self.text.grab_focus()
        self.text.set_position(-1)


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
