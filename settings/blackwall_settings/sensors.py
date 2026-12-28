"""The Sensors page: heat, fans, power and load while they happen, with the lowest and highest since it was opened."""
from __future__ import annotations

import sys
import threading
from collections import deque
from pathlib import Path

from gi.repository import GLib, Gtk, Pango

from . import store
from .kit import glide

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import blackwall_sensors as sensors  # noqa: E402

EVERY = 1500            # ms
KEPT = 80               # points of a line: two minutes
#: The large ones on top, as far as the machine has them.
TILES = [("cpu.heat", "Processor", "processor"), ("gpu.heat", "Graphics", "graphics"), ("rtx.heat", "RTX", "nvidia"), ("cpu.load", "Load", "speed"),
         ("bat.watts", "Power", "flash"), ("fan", "Fans", "fan"), ("mem.load", "Memory", "memory"), ("ssd.heat.0", "SSD", "disk")]
ART = Path(__file__).resolve().parents[1] / "icons/hicolor/scalable/apps"
GROUPS = {"Processor": "processor", "Graphics": "graphics", "RTX": "nvidia", "Fans": "fan", "Battery": "battery", "Memory": "memory",
          "Disk and network": "disk", "Elsewhere": "heat"}
CURVES = [("quiet", "Quieter"), ("default", "As shipped"), ("soft", "Soft"), ("cool", "Cooler")]
SCALE = {"°C": (25, 100), "%": (0, 100)}


def css(t) -> str:
    return f"""
.live {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: {t.r_lg}; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.live .words {{ padding: 13px 14px 34px 14px; }}
.sensor-group {{ margin: 18px 4px 8px 4px; }}
.sensor-group label {{ font-size: {t.size(15)}; font-weight: 700; }}
.live .trace {{ color: {t.accent.css}; }}
.live.high .trace, .live.high .number, .now.high {{ color: {t.warn.css}; }}
.live.critical .trace, .live.critical .number, .now.critical {{ color: {t.bad.css}; }}
.level {{ font-size: {t.size(11)}; font-weight: 700; border-radius: 999px; padding: 1px 8px; }}
.level.high {{ color: {t.warn.css}; background: {t.warn_hi.css}; }}
.level.critical {{ color: {t.bad.css}; background: {t.bad_hi.css}; }}
.i {{ font-family: {t.font_icon}; font-size: {t.size(15)}; color: {t.faint.css}; transition: color 160ms; }}
.i:hover {{ color: {t.accent.css}; }}
.why {{ font-size: {t.size(14)}; color: {t.muted.css}; }}
.now, .was {{ font-size: {t.size(14)}; font-feature-settings: "tnum"; }}
.now {{ font-weight: 600; }}
.was {{ color: {t.muted.css}; }}
.heads {{ padding: 9px 16px 5px 16px; }}
.heads label {{ font-size: {t.size(12)}; color: {t.faint.css}; }}
.sense {{ padding: 8px 16px; min-height: 22px; }}
.sense + .sense {{ box-shadow: inset 0 1px 0 {t.edge.css}; }}
.cores {{ padding: 14px 16px; }}
.cores trough {{ min-width: 9px; min-height: 44px; }}
.cores progress {{ min-width: 9px; min-height: 3px; }}
"""


def grade(widget: Gtk.Widget, level: str) -> None:
    for one in ("high", "critical"):
        (widget.add_css_class if one == level else widget.remove_css_class)(one)


def art(name: str, size: int) -> Gtk.Image:
    return Gtk.Image(file=str(ART / f"blackwall-{name}.svg"), pixel_size=size, valign=Gtk.Align.CENTER)


def info(key: str) -> Gtk.Label:
    """The i in a circle: what is normal, what is critical, what to try."""
    return Gtk.Label(label="󰋽", css_classes=["i"], tooltip_text=sensors.advice(key), visible=bool(sensors.advice(key)))


class Badge(Gtk.Label):
    def __init__(self):
        super().__init__(css_classes=["level"], visible=False, valign=Gtk.Align.CENTER)

    def put(self, level: str) -> None:
        grade(self, level)
        self.set_label(level.capitalize())
        self.set_visible(bool(level))


class Tile(Gtk.Overlay):
    """A number, and what it did in the last two minutes below it."""

    def __init__(self, title: str, key: str, picture: str):
        super().__init__(css_classes=["live"], overflow=Gtk.Overflow.HIDDEN, hexpand=True)
        self.points: deque[float] = deque(maxlen=KEPT)
        self.unit = "%"
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, css_classes=["words"])
        head = Gtk.Box(spacing=7)
        head.append(art(picture, 24))
        head.append(Gtk.Label(label=title, css_classes=["hint"], xalign=0))
        head.append(info(key))
        words.append(head)
        under = Gtk.Box(spacing=8, margin_top=4)
        self.number = Gtk.Label(label="…", css_classes=["number"], xalign=0)
        under.append(self.number)
        self.badge = Badge()
        under.append(self.badge)
        words.append(under)
        self.set_child(words)
        self.line = Gtk.DrawingArea(content_height=34, css_classes=["trace"], valign=Gtk.Align.END, can_target=False)
        self.line.set_draw_func(self.draw)
        self.add_overlay(self.line)

    def put(self, one) -> None:
        self.unit = one.unit
        self.points.append(one.value)
        self.number.set_label(sensors.shown(one.value, one.unit))
        grade(self, one.level)
        self.badge.put(one.level)
        self.line.queue_draw()

    def draw(self, area, c, wide, high) -> None:
        if len(self.points) < 2:
            return
        low, top = SCALE.get(self.unit, (0, max(max(self.points) * 1.25, 1)))
        colour = area.get_color()
        step = wide / (KEPT - 1)
        at = [(wide - (len(self.points) - 1 - i) * step, high - 3 - (high - 6) * max(0.0, min(1.0, (v - low) / (top - low))))
              for i, v in enumerate(self.points)]
        c.move_to(at[0][0], high)
        for x, y in at:
            c.line_to(x, y)
        c.line_to(wide, high)
        c.close_path()
        c.set_source_rgba(colour.red, colour.green, colour.blue, 0.13)
        c.fill()
        c.move_to(*at[0])
        for x, y in at[1:]:
            c.line_to(x, y)
        c.set_source_rgba(colour.red, colour.green, colour.blue, 0.9)
        c.set_line_width(1.6)
        c.stroke()


class Sensors(Gtk.Box):
    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=["page"], vexpand=True)
        self.window = window
        self.reader = sensors.Reader()
        self.range: dict[str, tuple[float, float]] = {}
        self.lines: dict[str, tuple] = {}
        self.tiles: dict[str, Tile] = {}
        self.cores: list[Gtk.ProgressBar] = []
        self.made: list = []            # what there is a row for: a card that wakes up adds some
        self.narrow = self.busy = False
        self.timer = self.looks = 0

        top = Gtk.Box(spacing=12)
        top.append(Gtk.Label(label="Sensors", css_classes=["title"], xalign=0, hexpand=True))
        again = Gtk.Button(label="Start over", css_classes=["push"], valign=Gtk.Align.CENTER, tooltip_text="Forget the lowest and the highest")
        again.connect("clicked", lambda *_: self.range.clear())
        top.append(again)
        self.append(top)
        self.why = Gtk.Label(label="Looking…", css_classes=["why"], xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, margin_bottom=14)
        self.append(self.why)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.field = Gtk.ScrolledWindow(child=self.body, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        glide(self.field)
        self.append(self.field)
        self.connect("map", lambda *_: self.go())
        self.connect("unmap", lambda *_: self.rest())

    def fit(self, narrow: bool) -> None:
        self.narrow, self.made = narrow, []

    def load(self) -> None:
        self.go()

    def view(self, _part: str) -> None:
        pass

    def go(self) -> None:
        if not self.timer:
            self.look()
            GLib.timeout_add(350, lambda: self.look() and False)        # loads need two looks
            self.timer = GLib.timeout_add(EVERY, self.look)

    def rest(self) -> None:
        """Nobody looks: nothing is measured, so the page costs nothing."""
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def look(self) -> bool:
        if not self.busy:
            self.busy = True
            threading.Thread(target=self.ask, daemon=True).start()
        return True

    def ask(self) -> None:
        try:
            now = self.reader.read()
        except Exception as problem:            # noqa: BLE001 - the next look may work
            GLib.idle_add(lambda said=str(problem): (self.why.set_label(f"The sensors do not answer: {said}"), setattr(self, "busy", False)) and False)
            return
        GLib.idle_add(lambda: self.told(now) and False)

    # ---- drawing

    def told(self, now: dict) -> None:
        self.busy = False
        keys = [(title, [s.key for s in some]) for title, some in now["groups"]]
        if keys != self.made:
            self.made = keys
            self.build(now)
        self.why.set_label(sensors.why(now))
        every = {s.key: s for _title, some in now["groups"] for s in some}
        for key, tile in self.tiles.items():
            if key == "fan":
                fastest = max((s for k, s in every.items() if k.startswith("fan.")), key=lambda s: s.value)
                tile.put(fastest)
            elif key in every:
                tile.put(every[key])
        self.looks += 1
        if self.looks < 3:                      # a load needs two looks: the first says 0
            self.range.clear()
        for key, one in every.items():
            low, high = self.range.get(key, (one.value, one.value))
            self.range[key] = low, high = min(low, one.value), max(high, one.value)
            name, shown, least, most, badge = self.lines[key]
            name.set_label(one.name)            # the battery's changes with what it does
            shown.set_label(sensors.shown(one.value, one.unit))
            grade(shown, one.level)
            badge.put(one.level)
            least.set_label(sensors.shown(low, one.unit))
            most.set_label(sensors.shown(high, one.unit))
        for (load, clock), bar in zip(now["cores"], self.cores):
            bar.set_fraction(max(0.0, min(1.0, load / 100)))
            bar.set_tooltip_text(f"{load:.0f}%" + (f" at {clock:.2f} GHz" if clock else ""))

    def build(self, now: dict) -> None:
        at = self.field.get_vadjustment().get_value()
        while child := self.body.get_first_child():
            self.body.remove(child)
        old, self.tiles, self.lines, self.cores = self.tiles, {}, {}, []
        there = {s.key for _title, some in now["groups"] for s in some}
        grid = Gtk.Grid(column_homogeneous=True, column_spacing=10, row_spacing=10)
        for key, title, picture in TILES:
            if key in there or key == "fan" and any(k.startswith("fan.") for k in there):
                tile = self.tiles[key] = Tile(title, "fan." if key == "fan" else key, picture)
                if key in old:
                    tile.points = old[key].points
                many = len(self.tiles) - 1
                across = 2 if self.narrow else 4
                grid.attach(tile, many % across, many // across, 1, 1)
        self.body.append(grid)
        for title, some in now["groups"]:
            head = Gtk.Box(spacing=9, css_classes=["sensor-group"])
            head.append(art(GROUPS.get(title, "services"), 24))
            head.append(Gtk.Label(label=title, xalign=0))
            self.body.append(head)
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"])
            card.append(self.line(("", "Now", "Lowest", "Highest"), "heads"))
            for one in some:
                line = self.line((one.name, "", "", ""), "sense", one.key)
                self.lines[one.key] = line.parts
                card.append(line)
            if title == "Fans" and sensors.fans_now():
                card.append(self.curves())
            if title == "Processor":
                bars = Gtk.Box(spacing=5, homogeneous=True, css_classes=["sense", "cores"])
                for _core in now["cores"]:
                    bar = Gtk.ProgressBar(orientation=Gtk.Orientation.VERTICAL, inverted=True, halign=Gtk.Align.CENTER, height_request=44)
                    self.cores.append(bar)
                    bars.append(bar)
                card.append(bars)
            self.body.append(card)
        if now["rtx"] == "asleep":
            self.body.append(Gtk.Label(label="The RTX is asleep. It shows up here while something uses it: asking would wake it.", css_classes=["hint"],
                                       xalign=0, wrap=True, margin_top=14, margin_start=4))
        GLib.idle_add(lambda: self.field.get_vadjustment().set_value(at) and False)

    def curves(self) -> Gtk.Box:
        """How the fans follow the heat, for the mode in use."""
        row = Gtk.Box(spacing=12, css_classes=["sense"])
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True, valign=Gtk.Align.CENTER)
        words.append(Gtk.Label(label="How they run", css_classes=["name"], xalign=0))
        words.append(Gtk.Label(label="Soft never stops them, also while it charges", css_classes=["hint"], xalign=0, wrap=True))
        row.append(words)
        pills = Gtk.Box(css_classes=["pills"], spacing=4, valign=Gtk.Align.CENTER)
        now, buttons = sensors.fans_now(), {}

        def choose(key: str) -> None:
            for one, button in buttons.items():
                (button.add_css_class if one == key else button.remove_css_class)("on")
            pills.set_sensitive(False)

            def work() -> None:
                ok, said = store.script("perf", "fans", key, timeout=30)
                GLib.idle_add(lambda: (pills.set_sensitive(True), None if ok else self.why.set_label(f"The fans did not change: {said}")) and False)
            threading.Thread(target=work, daemon=True).start()
        for key, title in CURVES:
            on = now.startswith(title)
            button = buttons[key] = Gtk.Button(label=title, css_classes=["pill", "tight"] + ["on"] * on, can_focus=False)
            button.connect("clicked", lambda _b, k=key: choose(k))
            pills.append(button)
        row.append(pills)
        return row

    def line(self, words: tuple, style: str, key: str = "") -> Gtk.Box:
        box = Gtk.Box(spacing=8, css_classes=[style])
        name = Gtk.Label(label=words[0], xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=["name"] if key else [])
        box.append(name)
        badge = Badge()
        if key:
            box.append(info(key))
            box.append(badge)
        box.append(Gtk.Box(hexpand=True))
        box.parts = [name]
        for n, word in enumerate(words[1:]):
            number = Gtk.Label(label=word, xalign=1, width_chars=9, css_classes=[] if not key else ["was"] if n else ["now"])
            box.append(number)
            box.parts.append(number)
        box.parts.append(badge)
        return box
