"""The card of a reminder that is due: bottom right, over everything, until it is answered.

blackwall-tools writes a file per reminder into reminders-due and starts this. One
process shows them all, and a card that was open when the machine went off is
there again the next time, because its file still is.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from ctypes import CDLL
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("GSK_RENDERER", "gl")     # Vulkan would wake a sleeping NVIDIA card
CDLL("libgtk4-layer-shell.so.0")                # has to be loaded before GTK

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gio, GLib, Gtk, Pango  # noqa: E402
from gi.repository import Gtk4LayerShell as Layer  # noqa: E402

from blackwall_theme.live import follow  # noqa: E402

from .kit import EASE  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import blackwall_tasks as tasks  # noqa: E402

ICONS = Path(__file__).resolve().parents[1] / "icons/hicolor/scalable/apps"
BELL = "/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga"
RINGS = 600         # seconds; nobody is there after ten minutes
STAYS = 12          # seconds, for a reminder that may go by itself


def css(t) -> str:
    return f"""
* {{ outline: none; }}
window {{ background: transparent; color: {t.fg.css}; font-family: {t.font_ui}; font-size: {t.size(14)}; }}
@keyframes in {{ from {{ opacity: 0; transform: translateX(60px); }} to {{ opacity: 1; transform: none; }} }}
@keyframes swing {{ 0%, 60%, 100% {{ transform: none; }} 10%, 30%, 50% {{ transform: rotate(-9deg); }} 20%, 40% {{ transform: rotate(9deg); }} }}
.card {{ backdrop-filter: blur(24px); background: linear-gradient(158deg, {t.glass_hi.css}, {t.glass.css} 45%, {t.glass_lo.css}); border-radius: 22px;
         padding: 16px; margin: 6px; box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 1px 0 {t.rim_top.css}; animation: in 320ms {EASE}; }}
.card.alarm {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}, inset 0 1px 0 {t.rim_top.css}; }}
.card.alarm image {{ animation: swing 1600ms infinite; }}
.about {{ font-size: {t.size(17)}; font-weight: 600; }}
.at {{ font-size: {t.size(13)}; color: {t.muted.css}; }}
button {{ border: none; box-shadow: none; border-radius: 12px; padding: 8px 12px; min-height: 0; font-weight: 600; font-size: {t.size(14)};
          background: {t.raised_hi.css}; color: {t.fg.css}; transition: background 160ms; }}
button:hover {{ background: {t.hover.css}; }}
button.main {{ background: {t.accent.css}; color: {t.on_accent.css}; }}
"""


def spotify_uri(text: str) -> str:
    """The song a link or a URI means, or nothing."""
    found = re.search(r"(?:open\.spotify\.com/(?:intl-\w+/)?|spotify:)(track|album|playlist)[/:]([A-Za-z0-9]{22})\b", text or "")
    return f"spotify:{found[1]}:{found[2]}" if found else ""


def said(*command) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=4).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


class Sound:
    """An alarm's sound, repeated until it is stopped. Turns the volume up when nobody could hear it."""
    def __init__(self, what: dict):
        self.player = None
        self.over = False
        self.before = said("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
        level = float((re.search(r"[\d.]+", self.before) or ["1"])[0])
        self.raised = "MUTED" in self.before or level < 0.3
        self.level = level
        if self.raised:
            said("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", str(max(level, 0.5)))
            said("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0")
        uri, file = what.get("uri", ""), what.get("file", "")
        self.spotify = spotify_uri(uri)
        if self.spotify:
            if said("playerctl", "-p", "spotify", "status"):
                said("playerctl", "-p", "spotify", "open", self.spotify)
            else:
                subprocess.Popen(["spotify", f"--uri={self.spotify}"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            # Signed out or no network: an alarm that stays silent is worse than the wrong sound.
            GLib.timeout_add_seconds(15, self.check)
        else:
            self.play(file if file and Path(file).is_file() else BELL)

    def play(self, file: str) -> None:
        self.player = subprocess.Popen(["mpv", "--no-config", "--no-video", "--really-quiet", "--loop-file=inf", "--", file],
                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def check(self) -> bool:
        if not self.over and said("playerctl", "-p", "spotify", "status") != "Playing":
            self.play(BELL)
        return False

    def stop(self) -> None:
        if self.over:
            return
        self.over = True
        if self.player:
            self.player.terminate()
            self.player.wait()
        if self.spotify:
            said("playerctl", "-p", "spotify", "pause")
        if self.raised:
            said("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", str(self.level))
            if "MUTED" in self.before:
                said("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1")


class Cards(Gtk.Window):
    def __init__(self, app, tools):
        super().__init__(application=app, decorated=False, default_width=396)
        self.tools, self.folder = tools, tools.STATE / "reminders-due"
        self.tasks = tasks.Tasks(tools)
        self.cards: dict[str, Gtk.Widget] = {}
        self.sounds: dict[str, Sound] = {}
        Layer.init_for_window(self)
        Layer.set_namespace(self, "bw_due")
        Layer.set_layer(self, Layer.Layer.OVERLAY)
        for edge in (Layer.Edge.BOTTOM, Layer.Edge.RIGHT):
            Layer.set_anchor(self, edge, True)
            Layer.set_margin(self, edge, 14)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_child(self.box)

    def look(self) -> None:
        for file in sorted(self.folder.glob("blackwall-remind-*")):
            if file.name not in self.cards:
                try:
                    self.add(file.name, json.loads(file.read_text()))
                except (OSError, ValueError, KeyError):
                    file.unlink(missing_ok=True)
        if not self.cards:
            self.close()

    def add(self, name: str, what: dict) -> None:
        alarm = bool(what.get("alarm"))
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, css_classes=["card"] + (["alarm"] if alarm else []))
        top = Gtk.Box(spacing=14)
        top.append(Gtk.Image(file=str(ICONS / f"blackwall-{'bell' if alarm else 'reminders'}.svg"), pixel_size=46, valign=Gtk.Align.START))
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER, hexpand=True)
        text.append(Gtk.Label(label=what["about"], css_classes=["about"], xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR,
                              max_width_chars=28, lines=4, ellipsize=Pango.EllipsizeMode.END))
        at = datetime.fromtimestamp(what.get("at", time.time()))
        late = datetime.now() - at
        when = f"{at:%H:%M}" if late.total_seconds() < 90 else f"{at:%a %H:%M}, while you were away"
        song = (what.get("sound") or {}).get("title", "")
        if what.get("of"):          # a step of a checklist: of which one
            text.append(Gtk.Label(label=what["of"], css_classes=["at"], xalign=0, ellipsize=Pango.EllipsizeMode.END))
        text.append(Gtk.Label(label=when + (f"  ·  {song}" if alarm and song else ""), css_classes=["at"], xalign=0, ellipsize=Pango.EllipsizeMode.END))
        top.append(text)
        card.append(top)
        answers = Gtk.Box(homogeneous=True, spacing=8)
        for title, minutes in (("10 min", 10), ("1 hour", 60), ("Stop" if alarm else "Done", 0)):
            button = Gtk.Button(label=title, css_classes=[] if minutes else ["main"])
            button.connect("clicked", lambda _b, m=minutes: self.answer(name, what, m))
            answers.append(button)
        card.append(answers)
        self.cards[name] = card
        self.box.append(card)
        if alarm and late.total_seconds() < RINGS:
            self.sounds[name] = Sound(what.get("sound") or {})
            GLib.timeout_add_seconds(RINGS, lambda: self.hush(name) and False)
        elif not alarm and not what.get("stay", True):
            GLib.timeout_add_seconds(STAYS, lambda: self.answer(name, what, 0, True) and False)

    def hush(self, name: str) -> None:
        if sound := self.sounds.pop(name, None):
            sound.stop()

    def answer(self, name: str, what: dict, minutes: int, by_itself: bool = False) -> None:
        card = self.cards.pop(name, None)
        if not card:
            return
        self.hush(name)
        if what.get("task"):
            later = datetime.now() + timedelta(minutes=minutes)
            self.tasks.answered(what, later.strftime(tasks.FORMAT) if minutes else "", by_itself)
        elif minutes:
            self.tools.set_reminder(f"{minutes}m {what['about']}", {k: what[k] for k in ("alarm", "stay", "sound") if k in what})
        (self.folder / name).unlink(missing_ok=True)
        self.box.remove(card)
        self.set_default_size(396, -1)
        if not self.cards:
            self.close()


def main(tools) -> int:
    GLib.set_prgname("dev.blackwall.due")
    app = Gtk.Application(application_id="dev.blackwall.due", flags=Gio.ApplicationFlags.FLAGS_NONE)

    def show(app) -> None:
        if not getattr(app, "style", None):
            app.style = follow(css)
        window = next(iter(app.get_windows()), None) or Cards(app, tools)
        window.present()
        window.look()

    def leave(app) -> None:
        for window in app.get_windows():
            for name in list(window.sounds):
                window.hush(name)
    app.connect("activate", show)
    app.connect("shutdown", leave)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 15, lambda: (leave(app), app.quit()) and False)
    return app.run(sys.argv[:1])
