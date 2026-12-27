"""Any day and any time: a month to click in and two wheels to turn."""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta

from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo

from .kit import EASE

ROW = 38            # the height of one number on a wheel
SHOWN = 5


def css(t) -> str:
    return f"""
.when {{ padding: 10px; }}
.when .month {{ font-size: {t.size(15)}; font-weight: 700; }}
.when .turn {{ font-family: {t.font_icon}; font-size: {t.size(16)}; min-width: 30px; min-height: 30px; padding: 0; border: none; box-shadow: none;
              background: transparent; color: {t.muted.css}; border-radius: 999px; }}
.when .turn:hover {{ background: {t.hover.css}; color: {t.fg.css}; }}
.when .turn:disabled {{ color: {t.faint.css}; }}
.when .weekday {{ font-size: {t.size(12)}; font-weight: 600; color: {t.faint.css}; min-height: 24px; }}
.when .date {{ min-width: 34px; min-height: 34px; padding: 0; border: none; box-shadow: none; background: transparent; border-radius: 999px;
              color: {t.fg.css}; font-size: {t.size(14)}; font-weight: 500; transition: background 160ms {EASE}; }}
.when .date:hover {{ background: {t.hover.css}; }}
.when .date:disabled {{ color: {t.faint.css}; opacity: 0.5; }}
.when .date.today {{ color: {t.accent.css}; font-weight: 700; }}
.when .date.on {{ background: {t.accent.css}; color: {t.on_accent.css}; font-weight: 700; }}
.when .wheels {{ background: {t.sunken.css}; border-radius: 18px; padding: 0 10px; box-shadow: inset 0 0 0 1px {t.edge.css}; }}
.when .wheel {{ color: {t.fg.css}; font-size: {t.size(24)}; font-weight: 600; border-radius: 14px; }}
.when .band {{ background: {t.accent_lo.css}; border-radius: 12px; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.when .dots {{ font-size: {t.size(24)}; font-weight: 700; color: {t.accent.css}; margin-bottom: 4px; }}
.when .means {{ font-size: {t.size(13)}; font-weight: 600; color: {t.accent.css}; }}
.when .means.over {{ color: {t.muted.css}; }}
.when .set {{ background: {t.accent.css}; color: {t.on_accent.css}; border: none; box-shadow: none; border-radius: 12px; padding: 8px 20px; min-height: 0;
             font-weight: 600; transition: opacity 160ms; }}
.when .set:hover {{ opacity: 0.88; }}
.when .set:disabled {{ opacity: 0.3; }}
"""


class Wheel(Gtk.DrawingArea):
    """Numbers that go round: turned by wheel, touchpad, dragging, a click, the arrows or by typing."""

    def __init__(self, many: int, value: int, changed, name: str):
        super().__init__(content_width=60, content_height=ROW * SHOWN, css_classes=["wheel"], focusable=True, tooltip_text=name)
        self.many, self.changed = many, changed
        self.at = self.to = float(value)        # where it is and where it glides to; not wrapped, so it never runs back
        self.last = value
        self.tick = self.frame = self.rest = 0
        self.typed = ""
        self.set_cursor(Gdk.Cursor.new_from_name("grab"))
        self.set_draw_func(self.paint)

        turn = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL)
        turn.connect("scroll", self.turned)
        turn.connect("scroll-end", lambda *_: self.glide(round(self.to)))
        self.add_controller(turn)
        pull = Gtk.GestureDrag()
        pull.connect("drag-begin", self.pulled)
        pull.connect("drag-update", lambda _g, _x, y: self.put(self.start - y / ROW))
        pull.connect("drag-end", self.let_go)
        self.add_controller(pull)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)

    @property
    def value(self) -> int:
        return round(self.to) % self.many

    def say(self) -> None:
        if self.value != self.last:
            self.last = self.value
            self.changed()

    def put(self, at: float) -> None:
        self.at = self.to = at
        self.queue_draw()
        self.say()

    def glide(self, to: float) -> None:
        self.to = float(to)
        self.say()
        if not self.tick:
            self.frame = 0
            self.tick = self.add_tick_callback(self.step)

    def step(self, _w, clock) -> bool:
        now = clock.get_frame_time()
        passed = min(0.05, (now - self.frame) / 1e6) if self.frame else 0.016
        self.frame = now
        self.at += (self.to - self.at) * (1 - math.exp(-passed * 18))
        if abs(self.to - self.at) < 0.004:
            self.at, self.tick = self.to, 0
        self.queue_draw()
        return bool(self.tick)

    def turned(self, control, _dx, dy) -> bool:
        if control.get_unit() == Gdk.ScrollUnit.WHEEL:
            # Some wheels report a notch in eight parts; together they are one number.
            self.glide(self.to + dy)
            if self.rest:
                GLib.source_remove(self.rest)
            self.rest = GLib.timeout_add(160, self.settle)
        else:
            self.put(self.to + dy / ROW)
        return True

    def settle(self) -> bool:
        self.rest = 0
        self.glide(round(self.to))
        return False

    def pulled(self, _g, _x, _y) -> None:
        self.start, self.typed = self.to, ""
        self.grab_focus()

    def let_go(self, gesture, _x, y) -> None:
        if abs(y) < 4:          # a click: the number under the pointer comes to the middle
            _ok, _x0, y0 = gesture.get_start_point()
            self.glide(round(self.start) + math.floor(y0 / ROW) - SHOWN // 2)
        else:
            self.glide(round(self.to))

    def key(self, _c, key, _code, _state) -> bool:
        by = {Gdk.KEY_Up: -1, Gdk.KEY_Down: 1, Gdk.KEY_Page_Up: -5, Gdk.KEY_Page_Down: 5}.get(key)
        digit = chr(Gdk.keyval_to_unicode(key) or 32)
        if by:
            self.typed = ""
            self.glide(round(self.to) + by)
        elif digit in "0123456789":
            self.typed = self.typed + digit if len(self.typed) == 1 and int(self.typed + digit) < self.many else digit
            aim = int(self.typed)
            now = round(self.to)
            away = (aim - now + self.many // 2) % self.many - self.many // 2       # the short way round
            self.glide(now + away)
        else:
            return False
        return True

    def paint(self, _a, cr, w, h) -> None:
        colour = self.get_color()
        middle = round(self.at)
        for n in range(middle - SHOWN // 2 - 1, middle + SHOWN // 2 + 2):
            off = n - self.at
            near = max(0.0, 1 - abs(off) / (SHOWN / 2 + 0.35))
            if near <= 0:
                continue
            words = self.create_pango_layout(f"{n % self.many:02d}")
            wide, high = words.get_pixel_size()
            size = 0.62 + 0.38 * max(0.0, 1 - abs(off) * 0.55)
            cr.save()
            cr.translate(w / 2, h / 2 + off * ROW * (1 - 0.05 * abs(off)))
            cr.scale(size, size)
            cr.set_source_rgba(colour.red, colour.green, colour.blue, colour.alpha * (near if abs(off) > 0.5 else 1))
            cr.move_to(-wide / 2, -high / 2)
            PangoCairo.show_layout(cr, words)
            cr.restore()


class Picker(Gtk.Box):
    """`done(datetime)` is called with the choice. With a `day` only the time is asked."""

    def __init__(self, start: datetime, done, say, day: date | None = None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12, css_classes=["when"])
        self.fixed, self.done, self.say = day, done, say
        self.day = day or start.date()
        self.month = self.day.replace(day=1)
        parts = Gtk.Box(spacing=14)
        if not day:
            parts.append(self.calendar())
        parts.append(self.wheels(start))
        self.append(parts)
        foot = Gtk.Box(spacing=12)
        # It takes what is left and asks for nothing, or the window would change its width with every turn.
        self.means = Gtk.Label(css_classes=["means"], xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END, margin_start=4,
                               width_chars=1, max_width_chars=1)
        self.set_size_request(320 if day else -1, -1)
        self.set = Gtk.Button(label="Set", css_classes=["set"], can_focus=False)
        self.set.connect("clicked", lambda *_: self.finish())
        foot.append(self.means)
        foot.append(self.set)
        self.append(foot)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.show()

    def key(self, _c, key, _code, _state) -> bool:
        if key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.finish()
        elif key in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_colon):
            (self.hour if key == Gdk.KEY_Left else self.minute).grab_focus()
        else:
            return False
        return True

    def wheels(self, start: datetime) -> Gtk.Widget:
        self.hour = Wheel(24, start.hour, self.show, "Hour")
        self.minute = Wheel(60, start.minute, self.show, "Minute")
        row = Gtk.Box(css_classes=["wheels"], halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, hexpand=bool(self.fixed))
        for part in (self.hour, Gtk.Label(label=":", css_classes=["dots"], valign=Gtk.Align.CENTER), self.minute):
            row.append(part)
        # The band behind the chosen numbers is under the wheels and takes no clicks.
        over = Gtk.Overlay(child=Gtk.Box(css_classes=["band"], valign=Gtk.Align.CENTER, height_request=ROW, margin_start=6, margin_end=6),
                           valign=Gtk.Align.CENTER)
        over.add_overlay(row)
        over.set_measure_overlay(row, True)
        return over

    def calendar(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        head = Gtk.Box(margin_start=8)
        self.title = Gtk.Label(css_classes=["month"], xalign=0, hexpand=True)
        self.back = Gtk.Button(label="󰅁", css_classes=["turn"], can_focus=False, tooltip_text="Month before")
        self.back.connect("clicked", lambda *_: self.turn(-1))
        on = Gtk.Button(label="󰅂", css_classes=["turn"], can_focus=False, tooltip_text="Next month")
        on.connect("clicked", lambda *_: self.turn(1))
        for part in (self.title, self.back, on):
            head.append(part)
        box.append(head)
        self.grid = Gtk.Grid(column_homogeneous=True, column_spacing=2, row_spacing=2)
        box.append(self.grid)
        return box

    def turn(self, by: int) -> None:
        many = self.month.year * 12 + self.month.month - 1 + by
        self.month = date(many // 12, many % 12 + 1, 1)
        self.show()

    def take(self, day: date) -> None:
        self.day = day
        self.month = day.replace(day=1)
        self.show()

    def chosen(self) -> datetime:
        return datetime(self.day.year, self.day.month, self.day.day, self.hour.value, self.minute.value)

    def show(self) -> None:
        if not hasattr(self, "means"):
            return
        if not self.fixed:
            self.draw_month()
        good = self.chosen() > datetime.now()
        self.set.set_sensitive(good)
        self.means.set_text(self.say(self.chosen()) if good else "Already over")
        (self.means.remove_css_class if good else self.means.add_css_class)("over")

    def draw_month(self) -> None:
        now = (self.month, self.day, date.today())
        if getattr(self, "drawn", None) == now:
            return
        self.drawn = now
        while child := self.grid.get_first_child():
            self.grid.remove(child)
        self.title.set_text(f"{self.month:%B %Y}")
        self.back.set_sensitive(self.month > date.today().replace(day=1))
        for n, name in enumerate(("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")):
            self.grid.attach(Gtk.Label(label=name, css_classes=["weekday"]), n, 0, 1, 1)
        first = self.month - timedelta(days=self.month.weekday())
        for n in range(42):         # always six weeks, so the window keeps its height
            day = first + timedelta(days=n)
            if day.month != self.month.month:
                self.grid.attach(Gtk.Box(height_request=34), n % 7, n // 7 + 1, 1, 1)
                continue
            button = Gtk.Button(label=str(day.day), css_classes=["date"] + ["today"] * (day == date.today()) + ["on"] * (day == self.day),
                                can_focus=False, sensitive=day >= date.today(), halign=Gtk.Align.CENTER)
            button.connect("clicked", lambda _b, d=day: self.take(d))
            self.grid.attach(button, n % 7, n // 7 + 1, 1, 1)

    def finish(self) -> None:
        if self.set.get_sensitive():
            self.done(self.chosen())
