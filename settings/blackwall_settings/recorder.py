"""The Recorder: one button to record, and what one wants to do with a recording afterwards."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

os.environ.setdefault("GSK_RENDERER", "gl")     # Vulkan would wake a sleeping NVIDIA card

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gst", "1.0")
from gi.repository import Gdk, Gio, GLib, Gst, Gtk, Pango  # noqa: E402

from blackwall_theme.live import follow  # noqa: E402

from . import sound, store  # noqa: E402
from .kit import EASE, glide, glyph, menu_css, pick  # noqa: E402

APP = "dev.blackwall.recorder"
FROM = [("mic", "\U000f036c", "Microphone"), ("computer", "\U000f0379", "Computer"), ("both", "\U000f0b69", "Both")]
SPEEDS = (1.0, 1.25, 1.5, 2.0, 0.75)
SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
COLOURS: dict = {}


def css(t) -> str:
    COLOURS.update(bar=t.fg, quiet=t.faint, accent=t.accent, bad=t.bad, chosen=t.accent_lo)
    return f"""
* {{ outline: none; }}
window {{ background: linear-gradient(158deg, {t.bg.alpha(38).css}, {t.bg.alpha(54).css}); color: {t.fg.css};
          font-family: {t.font_ui}; font-size: {t.size(14)}; box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 1px 0 {t.rim_top.css}; }}
.all {{ padding: 24px 24px 10px 24px; }}
.title {{ font-size: {t.size(28)}; font-weight: 700; }}
.glyph {{ font-family: {t.font_icon}; }}
.pills {{ background: {t.sunken.css}; border-radius: 999px; padding: 5px 6px; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.pill {{ background: transparent; border: none; box-shadow: none; border-radius: 999px; padding: 5px 13px; min-height: 0; color: {t.muted.css}; font-weight: 500;
         font-size: {t.size(13)}; transition: background 200ms {EASE}, color 200ms; }}
.pill:hover {{ color: {t.fg.css}; }}
.pill.on {{ background: {t.accent.css}; color: {t.on_accent.css}; }}
.stage {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: 22px; padding: 16px; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.stage.live {{ box-shadow: inset 0 0 0 1px {t.bad_edge.css}; }}
.name {{ font-size: {t.size(16)}; font-weight: 600; background: transparent; border: none; box-shadow: none; padding: 0; min-height: 0; }}
.time {{ font-size: {t.size(40)}; font-weight: 600; font-feature-settings: "tnum"; letter-spacing: -0.02em; }}
.sub {{ font-size: {t.size(13)}; color: {t.muted.css}; }}
.round {{ font-family: {t.font_icon}; font-size: {t.size(19)}; border: none; box-shadow: inset 0 0 0 1px {t.edge.css}; border-radius: 999px; min-width: 46px; min-height: 46px;
          padding: 0; background: {t.sunken.css}; color: {t.fg.css}; transition: background 180ms {EASE}; }}
.round:hover {{ background: {t.hover.css}; }}
.round:disabled {{ opacity: 0.3; }}
.big {{ min-width: 64px; min-height: 64px; font-size: {t.size(26)}; background: {t.bad.css}; color: #fff; box-shadow: none; }}
.big:hover {{ background: {t.bad.css}; opacity: 0.88; }}
.big.play {{ background: {t.accent.css}; color: {t.on_accent.css}; }}
.chip {{ background: {t.sunken.css}; color: {t.fg.css}; border: none; border-radius: 999px; padding: 5px 13px; min-height: 0; font-size: {t.size(13)};
         font-weight: 500; box-shadow: inset 0 0 0 1px {t.edge.css}; transition: background 180ms {EASE}; }}
.chip:hover {{ background: {t.accent_lo.css}; }}
.chip:disabled {{ opacity: 0.4; }}
{menu_css(t)}
.card {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: 18px; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.row {{ padding: 10px 10px 10px 14px; border-radius: 18px; transition: background 160ms; }}
.row:hover {{ background: {t.hover.css}; }}
.row.on .about {{ color: {t.accent.css}; }}
.about {{ font-size: {t.size(15)}; font-weight: 500; }}
.tool {{ font-family: {t.font_icon}; font-size: {t.size(16)}; background: transparent; border: none; box-shadow: none; color: {t.muted.css}; padding: 0;
         min-width: 32px; min-height: 32px; border-radius: 999px; transition: background 160ms, color 160ms; }}
.tool:hover {{ background: {t.hover.css}; color: {t.fg.css}; }}
.none .glyph {{ font-size: {t.size(46)}; color: {t.faint.css}; }}
.none .more {{ font-size: {t.size(17)}; font-weight: 600; }}
.toast {{ background: {t.bg.css}; border-radius: 999px; padding: 7px 8px 7px 18px; margin: 16px; box-shadow: inset 0 0 0 1px {t.rim.css}, 0 6px 20px rgba(0,0,0,0.4); }}
scrollbar {{ background: transparent; border: none; }}
scrollbar slider {{ background: {t.edge.css}; border: none; border-radius: 999px; min-width: 5px; }}
"""


class Wave(Gtk.DrawingArea):
    """Bars. While recording they run in from the right; afterwards a click goes there and a drag selects."""

    def __init__(self, go, chosen):
        super().__init__(content_height=104, hexpand=True)
        self.go, self.chosen = go, chosen
        self.live: list[float] | None = []
        self.bars: list[float] = []
        self.marks: list[float] = []
        self.spot, self.length = 0.0, 0.0
        self.range: tuple[float, float] | None = None
        self.set_draw_func(self.draw)
        drag = Gtk.GestureDrag()
        drag.connect("drag-update", lambda g, dx, _dy: self.dragged(g, dx))
        drag.connect("drag-end", lambda g, dx, _dy: self.dropped(g, dx))
        self.add_controller(drag)

    def at(self, x: float) -> float:
        return min(1.0, max(0.0, x / max(1, self.get_width()))) * self.length

    def dragged(self, gesture, dx: float) -> None:
        if self.live is None and abs(dx) > 4:
            _ok, x, _y = gesture.get_start_point()
            self.range = tuple(sorted((self.at(x), self.at(x + dx))))
            self.queue_draw()

    def dropped(self, gesture, dx: float) -> None:
        if self.live is not None:
            return
        _ok, x, _y = gesture.get_start_point()
        if abs(dx) <= 4:
            self.range = None
            self.go(self.at(x))
        self.chosen(self.range)
        self.queue_draw()

    def draw(self, _area, pen, wide, high) -> None:
        if not COLOURS:
            return

        def ink(name, alpha=1.0):
            c = COLOURS[name]
            pen.set_source_rgba(c.r / 255, c.g / 255, c.b / 255, c.a * alpha)
        gap, middle = 4, high / 2
        count = max(1, int(wide // gap))
        if self.live is not None:
            shown, first = self.live[-count:], count - len(self.live[-count:])
        else:
            first, many = 0, len(self.bars)
            shown = [max(self.bars[i * many // count:max(i * many // count + 1, (i + 1) * many // count)]) for i in range(count)] if many else []
        if self.range and self.length:
            a, b = (s / self.length * wide for s in self.range)
            ink("chosen")
            pen.rectangle(a, 0, b - a, high)
            pen.fill()
        pen.set_line_width(2.4)
        pen.set_line_cap(1)
        done = self.spot / self.length * wide if self.length else 0
        for i, loud in enumerate(shown):
            x = (first + i) * gap + gap / 2
            tall = max(1.0, (loud ** 0.6) * (high / 2 - 6))
            ink("bad" if self.live is not None else "accent" if x <= done else "bar", 1 if self.live is not None or x <= done else .45)
            pen.move_to(x, middle - tall)
            pen.line_to(x, middle + tall)
            pen.stroke()
        for i in range(first):
            ink("quiet", .5)
            pen.move_to(i * gap + gap / 2, middle)
            pen.line_to(i * gap + gap / 2, middle + .1)
            pen.stroke()
        if self.live is None and self.length:
            for spot in self.marks:
                ink("accent")
                pen.arc(spot / self.length * wide, 4, 3, 0, 6.3)
                pen.fill()


class Player:
    """Plays one file; faster and slower without changing the voice."""

    def __init__(self, ended):
        self.bin = Gst.ElementFactory.make("playbin", None)
        self.bin.set_property("flags", 0x2)                 # sound only
        self.bin.set_property("audio-filter", Gst.ElementFactory.make("scaletempo", None))
        self.speed, self.playing, self.wanted = 1.0, False, None
        bus = self.bin.get_bus()
        bus.add_signal_watch()
        bus.connect("message::eos", lambda *_: (self.stop(), ended()))
        bus.connect("message::error", lambda *_: (self.stop(), ended()))

    def open(self, path: Path) -> None:
        self.stop()
        self.bin.set_property("uri", path.as_uri())
        self.bin.set_state(Gst.State.PAUSED)
        self.bin.get_state(Gst.SECOND)

    def go(self, seconds: float) -> None:
        self.bin.seek(self.speed, Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE, Gst.SeekType.SET, int(seconds * Gst.SECOND),
                      Gst.SeekType.NONE, 0)
        self.bin.get_state(Gst.SECOND // 5)

    def where(self) -> float:
        ok, spot = self.bin.query_position(Gst.Format.TIME)
        return spot / Gst.SECOND if ok else 0.0

    def play(self, on: bool) -> None:
        self.playing = on
        self.bin.set_state(Gst.State.PLAYING if on else Gst.State.PAUSED)

    def stop(self) -> None:
        self.playing = False
        self.bin.set_state(Gst.State.NULL)


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Recorder", default_width=560, default_height=700, decorated=False)
        self.folder = sound.home()
        self.take: sound.Take | None = None
        self.open: Path | None = None
        self.lengths: dict[tuple, float] = {}
        self.busy = False
        self.awake = 0
        self.player = Player(self.ended)
        self.source = store.load().get("recorder", {}).get("from", "mic")
        if self.source not in sound.SOURCES:
            self.source = "mic"

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, css_classes=["all"])
        self.page = page
        head = Gtk.Box(spacing=12)
        head.append(Gtk.Label(label="Recorder", css_classes=["title"], xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END))
        self.pills = Gtk.Box(css_classes=["pills"], valign=Gtk.Align.CENTER)
        self.pill = {}
        for key, sign, name in FROM:
            inside = Gtk.Box(spacing=7)
            inside.append(glyph(sign))
            inside.append(Gtk.Label(label=name))
            button = Gtk.Button(child=inside, css_classes=["pill"], tooltip_text={"mic": "What you say", "computer": "What the computer plays",
                                                                                 "both": "A call: you and the others"}[key])
            button.connect("clicked", lambda _b, k=key: self.listen_to(k))
            self.pill[key] = button
            self.pills.append(button)
        head.append(self.pills)
        page.append(head)

        self.stage = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, css_classes=["stage"])
        top = Gtk.Box(spacing=8)
        self.name = Gtk.Text(css_classes=["name"], hexpand=True, max_length=100, tooltip_text="Click to give it another name")
        self.name.connect("activate", lambda *_: self.renamed())
        leave = Gtk.EventControllerFocus()
        leave.connect("leave", lambda *_: self.renamed())
        self.name.add_controller(leave)
        self.said = Gtk.Label(css_classes=["name"], xalign=0, hexpand=True)
        self.dots = Gtk.Button(label="\U000f01d8", css_classes=["tool"], tooltip_text="More")
        self.dots.connect("clicked", lambda b: self.menu(self.open, b))
        for part in (self.said, self.name, self.dots):
            top.append(part)
        self.stage.append(top)
        self.wave = Wave(self.jump, self.chosen)
        self.stage.append(self.wave)
        self.time = Gtk.Label(label="00:00.0", css_classes=["time"])
        self.hint = Gtk.Label(css_classes=["sub"], wrap=True, justify=Gtk.Justification.CENTER)
        self.stage.append(self.time)
        self.stage.append(self.hint)

        self.tools = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        for name, act in (("Keep only this", lambda: self.trim(False)), ("Cut this out", lambda: self.trim(True))):
            chip = Gtk.Button(label=name, css_classes=["chip"])
            chip.connect("clicked", lambda _b, a=act: a())
            self.tools.append(chip)
        self.stage.append(self.tools)

        keys = Gtk.Box(spacing=16, halign=Gtk.Align.CENTER, margin_top=2)
        self.left = self.round("", self.on_left)
        self.main = self.round("", self.on_main, "big")
        self.right = self.round("", self.on_right)
        for button in (self.left, self.main, self.right):
            button.set_valign(Gtk.Align.CENTER)
            keys.append(button)
        self.stage.append(keys)
        page.append(self.stage)

        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_bottom=14)
        self.scroll = Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        glide(self.scroll)
        page.append(self.scroll)
        self.over = Gtk.Overlay(child=page)
        self.set_child(self.over)
        self.toast_box: Gtk.Widget | None = None

        keyboard = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keyboard.connect("key-pressed", self.key)
        self.add_controller(keyboard)
        self.connect("close-request", self.closing)
        self.show_state()
        self.fill()
        threading.Thread(target=self.tidy, daemon=True).start()

    def round(self, tip: str, act, *extra) -> Gtk.Button:
        button = Gtk.Button(css_classes=["round", *extra], tooltip_text=tip, can_focus=False)
        button.connect("clicked", lambda *_: act())
        return button

    # ---- the stage

    def show_state(self) -> None:
        live, path = self.take, self.open
        (self.stage.add_css_class if live else self.stage.remove_css_class)("live")
        (self.main.add_css_class if path and not live else self.main.remove_css_class)("play")
        for key, button in self.pill.items():
            (button.add_css_class if key == self.source else button.remove_css_class)("on")
            button.set_sensitive(not live)
        self.name.set_visible(bool(path and not live))
        self.said.set_visible(not path or bool(live))
        self.dots.set_visible(bool(path and not live))
        self.tools.set_visible(bool(path and not live and self.wave.range))

        def dress(button, sign, tip, shown=True):
            button.set_label(sign)
            button.set_tooltip_text(tip)
            button.set_visible(shown)
        if live:
            self.said.set_label("Paused" if live.paused else "Recording")
            dress(self.left, "\U000f040a" if live.paused else "\U000f03e4", "Go on (Space)" if live.paused else "Pause (Space)")
            dress(self.main, "\U000f04db", "Stop and keep it (Ctrl+R)")
            dress(self.right, "\U000f00c3", "Mark this moment (M)")
            self.hint.set_label("")
        elif path:
            dress(self.left, f"{self.player.speed:g}×", "Speed")
            dress(self.main, "\U000f03e4" if self.player.playing else "\U000f040a", "Pause (Space)" if self.player.playing else "Play (Space)")
            dress(self.right, "\U000f044a", "A new recording (Ctrl+R)")
            self.hint.set_label("Drag over the sound to keep or cut a part")
        else:
            self.said.set_label("Ready")
            dress(self.left, "", "", False)
            dress(self.main, "\U000f036c", "Record (Ctrl+R)")
            dress(self.right, "", "", False)
            self.time.set_label("00:00.0")
            self.hint.set_label("")

    def on_main(self) -> None:
        if self.take:
            self.finish()
        elif self.open:
            self.play()
        else:
            self.record()

    def on_left(self) -> None:
        if self.take:
            self.take.paused = not self.take.paused
        else:
            self.player.speed = SPEEDS[(SPEEDS.index(self.player.speed) + 1) % len(SPEEDS)]
            self.player.go(self.wave.spot)
        self.show_state()

    def on_right(self) -> None:
        if self.take:
            self.take.mark()
            self.toast(f"Marked at {sound.clock(self.take.seconds)}")
        else:
            self.record()

    def listen_to(self, key: str) -> None:
        self.source = key
        store.save("recorder", "from", None if key == "mic" else key)
        self.show_state()

    def record(self) -> None:
        if self.take or self.busy:
            return
        self.shut()
        self.wave.live, self.wave.range = [], None
        silent = {"since": time.time()}

        def heard(loud: float) -> None:         # in the recorder's own thread
            if loud > 0.0005:
                silent["since"] = time.time()
            GLib.idle_add(self.heard, loud, time.time() - silent["since"] > 3)
        try:
            self.take = sound.Take(self.source, self.folder, heard)
        except OSError as wrong:
            self.toast(f"Could not start: {wrong.strerror or wrong}")
            return
        self.awake = self.get_application().inhibit(self, Gtk.ApplicationInhibitFlags.SUSPEND, "A recording runs")
        self.show_state()
        GLib.timeout_add(400, self.check, self.take)

    def check(self, take) -> bool:
        """A device that is not there ends the recording at once; say so instead of counting on."""
        if take is not self.take:
            return False
        if not take.thread.is_alive():
            self.finish()
            return False
        return True

    def heard(self, loud: float, silent: bool) -> bool:
        if self.take:
            if not self.take.paused:
                self.wave.live.append(loud)
                del self.wave.live[:-2000]
                self.wave.queue_draw()
            self.time.set_label(sound.clock(self.take.seconds, True))
            self.hint.set_label({"mic": "Nothing is heard. Is the microphone off?", "computer": "Nothing plays right now",
                                 "both": "Nothing is heard"}[self.source] if silent and not self.take.paused else "")
        return False

    def finish(self) -> None:
        take, self.take = self.take, None
        if self.awake:
            self.get_application().uninhibit(self.awake)
            self.awake = 0
        self.busy = True
        self.show_state()
        self.said.set_label("Saving…")

        def work():
            path = take.stop()
            GLib.idle_add(done, path)

        def done(path):
            self.busy = False
            self.fill()
            if path:
                self.look_at(path)
            else:
                self.wave.live = []
                self.wave.queue_draw()
                self.show_state()
                self.toast(f"Nothing was recorded. {take.error}".strip())
            return False
        threading.Thread(target=work, daemon=True).start()

    # ---- one recording

    def look_at(self, path: Path, play: bool = False) -> None:
        if self.take or self.busy:
            return
        if not path.exists():
            self.fill()
            return
        self.open = path
        self.name.set_text(path.stem)
        w = self.wave
        w.live, w.bars, w.range, w.spot = None, [], None, 0.0
        w.length, w.marks = self.long(path), sound.marks(path)
        w.queue_draw()
        self.player.open(path)
        self.time.set_label(sound.clock(0, True))
        self.show_state()
        self.light()

        def work():
            bars = sound.shape(path)
            GLib.idle_add(lambda: (self.open == path and (setattr(w, "bars", bars), w.queue_draw()), False)[1])
        threading.Thread(target=work, daemon=True).start()
        if play:
            self.play()

    def play(self) -> None:
        if not self.player.playing and self.wave.spot >= self.wave.length - .05:
            self.wave.spot = 0.0
        if not self.player.playing:
            self.player.go(self.wave.range[0] if self.wave.range and not self.wave.range[0] <= self.wave.spot < self.wave.range[1] else self.wave.spot)
            GLib.timeout_add(40, self.moved)
        self.player.play(not self.player.playing)
        self.show_state()

    def moved(self) -> bool:
        if not self.player.playing or not self.open:
            return False
        self.wave.spot = self.player.where()
        if self.wave.range and self.wave.spot >= self.wave.range[1]:       # only the chosen part
            self.player.play(False)
            self.wave.spot = self.wave.range[0]
            self.show_state()
        self.time.set_label(sound.clock(self.wave.spot, True))
        self.wave.queue_draw()
        return self.player.playing

    def ended(self) -> None:
        if self.open:
            self.player.open(self.open)
            self.wave.spot = 0.0
            self.wave.queue_draw()
            self.show_state()

    def jump(self, seconds: float) -> None:
        self.wave.spot = min(self.wave.length, max(0.0, seconds))
        self.player.go(self.wave.spot)
        self.time.set_label(sound.clock(self.wave.spot, True))
        self.wave.queue_draw()

    def chosen(self, span) -> None:
        self.show_state()
        if span:
            self.hint.set_label(f"{sound.clock(span[0], True)} to {sound.clock(span[1], True)}")

    def shut(self) -> None:
        self.player.stop()
        self.open = None
        self.light()

    def renamed(self) -> None:
        if self.open and self.name.get_text().strip() != self.open.stem:
            new = sound.rename(self.open, self.name.get_text())
            if new != self.open:
                self.open = new
                self.player.open(new)
                self.fill()
            self.name.set_text(self.open.stem)

    # ---- changes

    def work(self, words: str, act, done) -> None:
        """Something slow, away from the window."""
        if self.busy:
            return
        self.busy = True
        self.player.stop()
        self.show_state()
        self.toast(words)

        def run():
            try:
                told = act()
            except OSError as wrong:
                told = str(wrong)
            GLib.idle_add(back, told)

        def back(told):
            self.busy = False
            done(told)
            return False
        threading.Thread(target=run, daemon=True).start()

    def alter(self, path: Path, words: str, how: str) -> None:
        def done(wrong: str) -> None:
            self.look_at(path)
            self.fill()
            if wrong:
                self.toast(f"Not changed: {wrong}")
            else:
                self.toast(words, ("Undo", lambda: (sound.undo(path), self.fill(), self.look_at(path))))
        self.work("One moment…", lambda: sound.change(path, how), done)

    def trim(self, cut: bool) -> None:
        if self.open and self.wave.range:
            a, b = self.wave.range
            sound.marks_set(self.open, [])
            self.alter(self.open, "Cut out" if cut else "Kept only that part", sound.between(a, b, cut))

    def save_as(self, path: Path, kind: str) -> None:
        def done(out) -> None:
            self.look_at(path)
            self.fill()
            self.toast(f"Saved as {kind.upper()}" if isinstance(out, Path) else "Could not save it", ("Show", lambda: self.reveal(out)) if isinstance(out, Path) else None)
        self.work("One moment…", lambda: sound.copy_as(path, kind), done)

    def write_down(self, path: Path) -> None:
        def act():
            wav = path.parent / f".words-{os.getpid()}.wav"
            subprocess.run([*sound.FF, "-i", str(path), "-ac", "1", "-ar", "16000", str(wav)], capture_output=True)
            try:
                told = subprocess.run(["voxtype", "-q", "transcribe", str(wav)], capture_output=True, text=True)
            finally:
                wav.unlink(missing_ok=True)
            if told.returncode or not told.stdout.strip():
                return None
            out = path.with_suffix(".txt")
            out.write_text(told.stdout.strip() + "\n")
            return out

        def done(out) -> None:
            self.look_at(path)
            self.toast("The words are beside it" if isinstance(out, Path) else "No words were found",
                       ("Open", lambda: Gio.AppInfo.launch_default_for_uri(out.as_uri(), None)) if isinstance(out, Path) else None)
        self.work("Listening to it…", act, done)

    def throw(self, path: Path) -> None:
        if path == self.open:
            self.shut()
            self.wave.live = []
            self.wave.queue_draw()
            self.show_state()
        try:
            Gio.File.new_for_path(str(path)).trash(None)
        except GLib.Error as wrong:
            self.toast(wrong.message)
            return
        self.fill()
        self.toast("In the trash", ("Show", lambda: Gio.AppInfo.launch_default_for_uri("trash:///", None)))

    def reveal(self, path: Path) -> None:
        subprocess.Popen(["dbus-send", "--session", "--dest=org.freedesktop.FileManager1", "--type=method_call", "/org/freedesktop/FileManager1",
                          "org.freedesktop.FileManager1.ShowItems", f"array:string:{path.as_uri()}", "string:"], start_new_session=True)

    def menu(self, path: Path | None, beside: Gtk.Widget) -> None:
        if not path or self.take or self.busy:
            return
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        pop = Gtk.Popover(child=box, has_arrow=False, position=Gtk.PositionType.BOTTOM)
        pop.set_parent(self.page)               # a button gives a menu no place of its own
        ok, place = beside.compute_bounds(self.page)
        spot = Gdk.Rectangle()
        spot.x, spot.y, spot.width, spot.height = (int(v) for v in (place.get_x(), place.get_y(), place.get_width(), place.get_height()))
        pop.set_pointing_to(spot)
        pop.connect("closed", lambda p: GLib.idle_add(lambda: p.unparent() and False))

        def line(sign, name, act, stays=False):
            box.append(pick(sign, name, act if stays else lambda: (pop.popdown(), act())))

        def clear():
            while child := box.get_first_child():
                box.remove(child)

        def kinds():
            clear()
            for kind, about in (("mp3", "MP3, plays anywhere"), ("m4a", "M4A, for phones"), ("opus", "Opus, the smallest"), ("wav", "WAV, untouched")):
                line("\U000f0e2a", about, lambda k=kind: self.save_as(path, k))

        line("\U000f147d", "Less noise", lambda: self.alter(path, "Less noise", sound.CHANGES["clean"]))
        line("\U000f057e", "Even loudness", lambda: self.alter(path, "Even loudness", sound.CHANGES["level"]))
        line("\U000f04ad", "Without the pauses", lambda: self.alter(path, "Pauses are gone", sound.CHANGES["pauses"]))
        if shutil.which("voxtype"):
            line("\U000f09ed", "Write down the words", lambda: self.write_down(path))
        line("\U000f0193", "Save a copy as…", kinds, stays=True)
        line("\U000f048a", "Send to a device", lambda: subprocess.Popen([SCRIPTS / "blackwall-share", "send", str(path)], start_new_session=True))
        line("\U000f024b", "Show in its folder", lambda: self.reveal(path))
        line("\U000f0a7a", "Move to the trash", lambda: self.throw(path))
        pop.popup()

    # ---- the list

    def long(self, path: Path) -> float:
        about = path.stat()
        key = (path.name, about.st_size, about.st_mtime_ns)
        if key not in self.lengths:
            self.lengths[key] = sound.length(path)
        return self.lengths[key]

    def tidy(self) -> None:
        saved = sound.rescue(self.folder) if self.folder.is_dir() else []
        sound.forget_old(self.folder)
        if saved:
            GLib.idle_add(lambda: (self.fill(), self.toast("A recording that was cut off is back"), False)[2])

    def fill(self) -> None:
        while child := self.list.get_first_child():
            self.list.remove(child)
        self.rows = {}
        found = sound.all_of(self.folder)
        if not found:
            none = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["none"], valign=Gtk.Align.CENTER, vexpand=True)
            none.append(glyph("\U000f0386"))
            none.append(Gtk.Label(label="No recordings yet", css_classes=["more"]))
            none.append(Gtk.Label(label="They are kept in Music, Recordings", css_classes=["sub"]))
            self.list.append(none)
            return
        now = datetime.now().date()
        for path in found[:200]:
            row = Gtk.Box(spacing=8, css_classes=["card", "row"])
            play = Gtk.Button(label="\U000f040a", css_classes=["tool"], tooltip_text="Play", valign=Gtk.Align.CENTER, can_focus=False)
            play.connect("clicked", lambda _b, p=path: self.look_at(p, play=True))
            words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, hexpand=True, valign=Gtk.Align.CENTER)
            words.append(Gtk.Label(label=path.stem, css_classes=["about"], xalign=0, ellipsize=Pango.EllipsizeMode.END))
            at = datetime.fromtimestamp(path.stat().st_mtime)
            day = {0: "Today", 1: "Yesterday"}.get((now - at.date()).days, f"{at:%-d %B}")
            about = Gtk.Label(label=f"{day}, {at:%H:%M}", css_classes=["sub"], xalign=0)
            words.append(about)
            more = Gtk.Button(label="\U000f01d8", css_classes=["tool"], tooltip_text="More", valign=Gtk.Align.CENTER, can_focus=False)
            more.connect("clicked", lambda b, p=path: self.menu(p, b))
            for part in (play, words, more):
                row.append(part)
            press = Gtk.GestureClick()
            press.connect("released", lambda _g, _n, _x, _y, p=path: self.look_at(p))
            words.add_controller(press)
            right = Gtk.GestureClick(button=3)
            right.connect("released", lambda _g, _n, _x, _y, p=path, b=more: self.menu(p, b))
            row.add_controller(right)
            self.rows[path] = row
            self.list.append(row)
            self.measure(path, about)
        self.light()

    def measure(self, path: Path, about: Gtk.Label) -> None:
        """Lengths come one after another, so a long list opens at once."""
        def step() -> bool:
            if about.get_root() and path.exists():
                kind = "" if path.suffix == ".flac" else f", {path.suffix[1:].upper()}"
                about.set_label(f"{about.get_label()}  ·  {sound.clock(self.long(path))}{kind}")
            return False
        GLib.idle_add(step, priority=GLib.PRIORITY_LOW)

    def light(self) -> None:
        for path, row in getattr(self, "rows", {}).items():
            (row.add_css_class if path == self.open else row.remove_css_class)("on")

    # ---- the rest

    def toast(self, words: str, act=None) -> None:
        if self.toast_box:
            self.over.remove_overlay(self.toast_box)
        box = Gtk.Box(spacing=12, css_classes=["toast"], halign=Gtk.Align.CENTER, valign=Gtk.Align.END)
        box.append(Gtk.Label(label=words, margin_end=10, margin_top=4, margin_bottom=4, ellipsize=Pango.EllipsizeMode.END))
        if act:
            button = Gtk.Button(label=act[0], css_classes=["chip"])
            button.connect("clicked", lambda *_: (gone(), act[1]()))
            box.append(button)
        self.toast_box = box
        self.over.add_overlay(box)

        def gone() -> bool:
            if self.toast_box is box:
                self.over.remove_overlay(box)
                self.toast_box = None
            return False
        GLib.timeout_add(6000 if act else 3000, gone)

    def key(self, _control, key, _code, state) -> bool:
        name, control = Gdk.keyval_name(key), state & Gdk.ModifierType.CONTROL_MASK
        if control and name in ("r", "R"):
            self.finish() if self.take else self.record()
            return True
        if isinstance(self.get_focus(), Gtk.Text):
            if name == "Escape":
                self.name.set_text(self.open.stem if self.open else "")
                self.set_focus(None)
                return True
            return False
        if name == "Escape":
            self.close()
        elif name == "space":
            self.on_left() if self.take else self.on_main()
        elif self.take and name in ("m", "M"):
            self.on_right()
        elif self.open and not self.take and name in ("Left", "Right"):
            self.jump(self.wave.spot + (5 if name == "Right" else -5))
        elif self.open and not self.take and name == "Delete":
            self.throw(self.open)
        else:
            return False
        return True

    def closing(self, *_args) -> bool:
        """What is being recorded is kept."""
        self.player.stop()
        if self.take:
            self.take.stop()
        return False


def main() -> int:
    if sys.argv[1:2] in (["-h"], ["--help"]):
        print("blackwall-recorder [--record]    record the microphone, the computer, or both")
        return 0
    Gst.init(None)
    GLib.set_prgname(APP)
    app = Gtk.Application(application_id=APP, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)

    def start(app, line) -> int:
        if not getattr(app, "style", None):
            app.style = follow(css)
        window = app.get_active_window() or Window(app)
        window.present()
        if "--record" in line.get_arguments():
            window.finish() if window.take else window.record()
        return 0
    app.connect("command-line", start)
    return app.run(sys.argv)
