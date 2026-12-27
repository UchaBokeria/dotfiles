"""The Sensors page: heat, fans, power and load while they happen, with the lowest and highest since it was opened."""
from __future__ import annotations

import sys
import threading
from collections import deque
from pathlib import Path

from gi.repository import GLib, Gtk, Pango

from .kit import glide

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import blackwall_sensors as sensors  # noqa: E402

EVERY = 1500            # ms
KEPT = 80               # points of a line: two minutes
#: The large ones on top, as far as the machine has them.
TILES = [("cpu.heat", "Processor"), ("gpu.heat", "Graphics"), ("rtx.heat", "RTX"), ("cpu.load", "Load"), ("bat.watts", "Power"),
         ("fan", "Fans"), ("mem.load", "Memory"), ("ssd.heat.0", "SSD")]
SCALE = {"°C": (25, 100), "%": (0, 100)}


def css(t) -> str:
    return f"""
.live {{ background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); border-radius: {t.r_lg}; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.live .words {{ padding: 13px 16px 34px 16px; }}
.live .trace {{ color: {t.accent.css}; }}
.live.hot .trace, .live.hot .number, .now.hot {{ color: {t.warn.css}; }}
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


class Tile(Gtk.Overlay):
    """A number, and what it did in the last two minutes below it."""

    def __init__(self, title: str):
        super().__init__(css_classes=["live"], overflow=Gtk.Overflow.HIDDEN, hexpand=True)
        self.points: deque[float] = deque(maxlen=KEPT)
        self.unit = "%"
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, css_classes=["words"])
        words.append(Gtk.Label(label=title, css_classes=["hint"], xalign=0))
        self.number = Gtk.Label(label="…", css_classes=["number"], xalign=0)
        words.append(self.number)
        self.set_child(words)
        self.line = Gtk.DrawingArea(content_height=34, css_classes=["trace"], valign=Gtk.Align.END, can_target=False)
        self.line.set_draw_func(self.draw)
        self.add_overlay(self.line)

    def put(self, one) -> None:
        self.unit = one.unit
        self.points.append(one.value)
        self.number.set_label(sensors.shown(one.value, one.unit))
        (self.add_css_class if one.hot and one.value >= one.hot else self.remove_css_class)("hot")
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
            name, shown, least, most = self.lines[key]
            name.set_label(one.name)            # the battery's changes with what it does
            shown.set_label(sensors.shown(one.value, one.unit))
            (shown.add_css_class if one.hot and one.value >= one.hot else shown.remove_css_class)("hot")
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
        for key, title in TILES:
            if key in there or key == "fan" and any(k.startswith("fan.") for k in there):
                tile = self.tiles[key] = Tile(title)
                if key in old:
                    tile.points = old[key].points
                many = len(self.tiles) - 1
                across = 2 if self.narrow else 4
                grid.attach(tile, many % across, many // across, 1, 1)
        self.body.append(grid)
        for title, some in now["groups"]:
            self.body.append(Gtk.Label(label=title, css_classes=["group"], xalign=0))
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"])
            card.append(self.line(("", "Now", "Lowest", "Highest"), "heads"))
            for one in some:
                line = self.line((one.name, "", "", ""), "sense")
                self.lines[one.key] = line.parts
                card.append(line)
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

    def line(self, words: tuple, style: str) -> Gtk.Box:
        box = Gtk.Box(spacing=8, css_classes=[style])
        box.parts = []
        for i, word in enumerate(words):
            label = Gtk.Label(label=word, xalign=0 if i == 0 else 1, hexpand=i == 0, ellipsize=Pango.EllipsizeMode.END if i == 0 else Pango.EllipsizeMode.NONE,
                              width_chars=-1 if i == 0 else 9, css_classes=[] if style == "heads" else ["name" if i == 0 else "now" if i == 1 else "was"])
            box.append(label)
            box.parts.append(label)
        return box
