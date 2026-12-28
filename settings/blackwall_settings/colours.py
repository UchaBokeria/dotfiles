"""Choosing a colour: a field for how strong and how light, a rainbow, and the number."""
from __future__ import annotations

import colorsys
import re
import threading

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from . import store  # noqa: E402

READY = ("#ff5f57", "#ff8a3d", "#f5c542", "#5fd068", "#35c5c9", "#4d9dff", "#8b7bff", "#d56bf0", "#ff6fa8", "#c9ced6")


def css(t) -> str:
    return f"""
.colour {{ background: {t.raised_hi.css}; border: none; border-radius: 999px; padding: 4px 14px 4px 5px; min-height: 26px; box-shadow: inset 0 0 0 1px {t.rim.css}; }}
.colour:hover {{ background: {t.hover.css}; }}
.colour label {{ font-family: {t.font_mono}; font-size: {t.size(13)}; color: {t.fg.css}; }}
.mixer {{ padding: 10px; }}
.ready {{ padding: 2px; min-width: 0; min-height: 0; background: transparent; border: none; box-shadow: none; border-radius: 999px; }}
.ready:hover {{ background: {t.hover.css}; }}
"""


def parts(text: str) -> tuple[float, float, float]:
    return tuple(int(text[i:i + 2], 16) / 255 for i in (1, 3, 5))


def dot(colour, size: int) -> Gtk.DrawingArea:
    """A round sample. `colour` gives #rrggbb whenever it is drawn."""
    area = Gtk.DrawingArea(content_width=size, content_height=size, valign=Gtk.Align.CENTER)

    def draw(_a, cr, w, h) -> None:
        cr.arc(w / 2, h / 2, w / 2 - 1, 0, 6.3)
        cr.set_source_rgb(*parts(colour()))
        cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, 0.28)
        cr.set_line_width(1)
        cr.stroke()
    area.set_draw_func(draw)
    return area


def rounded(cr, w: float, h: float, r: float) -> None:
    cr.new_sub_path()
    for x, y, a in ((w - r, r, -1), (w - r, h - r, 0), (r, h - r, 1), (r, r, 2)):
        cr.arc(x, y, r, a * 1.5708, (a + 1) * 1.5708)
    cr.close_path()


class Mixer(Gtk.Box):
    def __init__(self, start: str, moved):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12, css_classes=["mixer"])
        self.moved, self.quiet = moved, False
        self.hue, self.strong, self.light = colorsys.rgb_to_hsv(*parts(start))
        self.field = self.area(250, 150, self.draw_field, self.in_field)
        self.band = self.area(250, 18, self.draw_band, self.in_band)
        self.append(self.field)
        self.append(self.band)
        ready = Gtk.Box(homogeneous=True)
        for one in READY:
            button = Gtk.Button(child=dot(lambda c=one: c, 20), css_classes=["ready"], halign=Gtk.Align.CENTER, tooltip_text=one)
            button.connect("clicked", lambda _b, c=one: self.put(c))
            ready.append(button)
        self.append(ready)
        self.text = Gtk.Text(css_classes=["field"], width_chars=9, max_length=7, hexpand=True, text=start)
        self.text.connect("changed", lambda *_: self.typed())
        self.foot = Gtk.Box(spacing=8)
        self.foot.append(self.text)
        self.append(self.foot)

    @staticmethod
    def area(width: int, height: int, draw, at) -> Gtk.DrawingArea:
        area = Gtk.DrawingArea(content_width=width, content_height=height, cursor=Gdk.Cursor.new_from_name("crosshair"))
        area.set_draw_func(draw)
        drag = Gtk.GestureDrag()
        inside = lambda x, y: at(min(1, max(0, x / area.get_width())), min(1, max(0, y / area.get_height())))  # noqa: E731
        drag.connect("drag-begin", lambda _g, x, y: inside(x, y))
        drag.connect("drag-update", lambda g, dx, dy: inside(g.get_start_point()[1] + dx, g.get_start_point()[2] + dy))
        area.add_controller(drag)
        return area

    def colour(self) -> str:
        return "#" + "".join(f"{round(c * 255):02x}" for c in colorsys.hsv_to_rgb(self.hue, self.strong, self.light))

    def in_field(self, x: float, y: float) -> None:
        self.strong, self.light = x, 1 - y
        self.show()

    def in_band(self, x: float, _y: float) -> None:
        self.hue = min(x, 0.9999)
        self.show()

    def put(self, colour: str) -> None:
        hue, self.strong, self.light = colorsys.rgb_to_hsv(*parts(colour))
        self.hue = hue if self.strong else self.hue       # a grey has none: keep where the rainbow stands
        self.show()

    def typed(self) -> None:
        words = self.text.get_text().strip()
        if not self.quiet and re.fullmatch(r"#?[0-9a-fA-F]{6}", words):
            self.quiet = True
            self.put("#" + words.lstrip("#").lower())
            self.quiet = False

    def show(self) -> None:
        if not self.quiet:
            self.quiet = True
            self.text.set_text(self.colour())
            self.quiet = False
        self.field.queue_draw()
        self.band.queue_draw()
        self.moved(self.colour())

    def draw_field(self, _a, cr, w, h) -> None:
        rounded(cr, w, h, 12)
        cr.clip()
        cr.set_source_rgb(*colorsys.hsv_to_rgb(self.hue, 1, 1))
        cr.paint()
        for end, rgb in (((w, 0), (1, 1, 1)), ((0, h), (0, 0, 0))):
            shade = cairo.LinearGradient(0, 0, *end)
            shade.add_color_stop_rgba(0, *rgb, 1 if rgb[0] else 0)
            shade.add_color_stop_rgba(1, *rgb, 0 if rgb[0] else 1)
            cr.set_source(shade)
            cr.paint()
        self.mark(cr, min(w - 8, max(8, self.strong * w)), min(h - 8, max(8, (1 - self.light) * h)), parts(self.colour()))

    def draw_band(self, _a, cr, w, h) -> None:
        rounded(cr, w, h, h / 2)
        cr.clip()
        shade = cairo.LinearGradient(0, 0, w, 0)
        for i in range(7):
            shade.add_color_stop_rgb(i / 6, *colorsys.hsv_to_rgb(i / 6, 1, 1))
        cr.set_source(shade)
        cr.paint()
        self.mark(cr, min(w - 9, max(9, self.hue * w)), h / 2, colorsys.hsv_to_rgb(self.hue, 1, 1))

    @staticmethod
    def mark(cr, x: float, y: float, rgb) -> None:
        cr.arc(x, y, 7, 0, 6.3)
        cr.set_source_rgb(*rgb)
        cr.fill_preserve()
        cr.set_source_rgb(1, 1, 1)
        cr.set_line_width(2.2)
        cr.stroke()


class Button(Gtk.Box):
    """The colour now. A click opens the mixer; `use(#rrggbb)` gets what was chosen, `use(None)` when the wallpaper's is wanted back."""

    def __init__(self, now: str, own: bool, use):
        super().__init__(spacing=6)
        self.start = self.now = now.lower()
        self.use = use
        if own:
            back = Gtk.Button(label="\U000f054c", css_classes=["reset"], valign=Gtk.Align.CENTER, tooltip_text="Back to the wallpaper's colour")
            back.connect("clicked", lambda *_: use(None))
            self.append(back)
        inside = Gtk.Box(spacing=9)
        self.sample = dot(lambda: self.now, 24)
        self.name = Gtk.Label(label=self.now)
        inside.append(self.sample)
        inside.append(self.name)
        self.button = Gtk.Button(child=inside, css_classes=["colour"])
        self.button.connect("clicked", self.open)
        self.append(self.button)

    def moved(self, colour: str) -> None:
        self.now = colour
        self.name.set_label(colour)
        self.sample.queue_draw()

    def open(self, *_) -> None:
        self.keep = False
        mixer = Mixer(self.now, self.moved)
        pop = Gtk.Popover(child=mixer, has_arrow=False, position=Gtk.PositionType.BOTTOM, halign=Gtk.Align.END)
        pop.set_parent(self.button)

        def finish(*_) -> None:
            self.keep = True
            pop.popdown()

        def closed(*_) -> None:
            GLib.idle_add(lambda: pop.unparent() and False)
            if not self.keep:
                self.moved(self.start)
            elif self.now != self.start:
                self.use(self.now)
        screen = Gtk.Button(label="󰈊", css_classes=["reset"], tooltip_text="Take one from the screen")
        screen.connect("clicked", lambda *_: (pop.popdown(), self.from_screen()))
        go = Gtk.Button(label="Use", css_classes=["push", "go"])
        go.connect("clicked", finish)
        mixer.text.connect("activate", finish)
        mixer.foot.append(screen)
        mixer.foot.append(go)
        pop.connect("closed", closed)
        self.mixer = mixer
        pop.popup()

    def from_screen(self) -> None:
        def work() -> None:
            ok, said = store.run("hyprpicker", "-f", "hex", "-n", timeout=60)
            found = re.search(r"#[0-9a-fA-F]{6}", said) if ok else None
            if found:
                GLib.idle_add(lambda: (self.moved(found[0].lower()), self.use(self.now)) and False)
        threading.Thread(target=work, daemon=True).start()
