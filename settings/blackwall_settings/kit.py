"""Pieces every window of the rice shares: a wheel that glides, icons, small widgets."""
from __future__ import annotations

import math

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

EASE = "cubic-bezier(0.32, 0.72, 0, 1)"

#: The first word of a button says which colour it gets.
TAKES = {"remove", "forget", "delete", "cancel", "reject", "stop", "disconnect", "uninstall", "clear", "end", "close", "don't", "off"}
GIVES = {"add", "save", "keep", "apply", "install", "update", "use", "connect", "allow", "confirm", "ok", "yes", "agree", "start", "set"}


def tone(title: str) -> list[str]:
    """`neg` for what takes away or says no, `pos` for what agrees or adds."""
    first = title.lower().split()[0] if title.split() else ""
    return ["neg"] if first in TAKES or title == "Go back" else ["pos"] if first in GIVES else []


class Way:
    """Where one direction of a page is going. Time is in seconds, places in pixels.

    A wheel sets a goal and the page eases to it. Fingers move the page along
    with them, a touch softened, and when they leave it the page runs on and
    slows down over about a second, as on a phone."""
    WHEEL, FINGERS, FREE = 13.0, 45.0, 2.6       # how fast the rest of the way shrinks, per second

    def __init__(self):
        self.goal, self.rate, self.set, self.lately = None, self.WHEEL, None, []

    def wheel(self, at: float, by: float) -> None:
        self.goal, self.rate = (self.goal if self.goal is not None else at) + by, self.WHEEL
        self.lately = []

    def fingers(self, at: float, by: float, now: float) -> None:
        if self.rate != self.FINGERS or self.goal is None:
            self.goal = at                      # they catch a page that is still running
            self.rate = self.FINGERS
        self.goal += by
        self.lately = [(t, d) for t, d in self.lately if now - t < 0.09] + [(now, by)]

    def leave(self, at: float, now: float) -> None:
        """The fingers are gone: go on as fast as they were, unless they rested first."""
        last, self.lately = [(t, d) for t, d in self.lately if now - t < 0.09], []
        if self.rate != self.FINGERS or len(last) < 3:
            return
        speed = sum(d for _t, d in last[1:]) / max(0.008, last[-1][0] - last[0][0])
        speed = max(-6000.0, min(6000.0, speed))
        if abs(speed) > 60:
            self.goal, self.rate = at + speed / self.FREE, self.FREE

    def step(self, at: float, low: float, high: float, passed: float) -> float | None:
        """The next place; None when there is nothing left to do."""
        if self.goal is None or (self.set is not None and abs(at - self.set) > 2):      # somebody else moved the page
            self.goal = self.set = None
            return None
        goal = min(high, max(low, self.goal))
        if self.rate != self.FREE:
            self.goal = goal
        spot = min(high, max(low, at + (self.goal - at) * (1 - math.exp(-passed * self.rate))))
        if abs(goal - spot) < 0.4:
            self.goal, spot = None, goal
        self.set = None if self.goal is None else spot
        return spot


def glide(scroller: Gtk.ScrolledWindow, step: float = 110) -> None:
    """Move a page smoothly under a wheel and under fingers, both ways. GTK jumps
    a whole step per notch, and stops soon after the fingers do."""
    ways = {"x": Way(), "y": Way()}
    spots = {"x": scroller.get_hadjustment, "y": scroller.get_vadjustment}
    run = {"tick": 0, "last": 0, "axis": None, "over": (0.0, 0.0)}

    def room(widget: Gtk.ScrolledWindow, axis: str) -> bool:
        spot = widget.get_hadjustment() if axis == "x" else widget.get_vadjustment()
        policy = widget.get_policy()[0 if axis == "x" else 1]
        return policy != Gtk.PolicyType.NEVER and spot.get_upper() - spot.get_page_size() > 1

    def inside(axis: str) -> bool:
        """Is there a smaller list under the pointer that scrolls this way itself?"""
        one = scroller.pick(*run["over"], Gtk.PickFlags.DEFAULT)
        while one and one is not scroller:
            if isinstance(one, Gtk.ScrolledWindow) and room(one, axis):
                return True
            one = one.get_parent()
        return False

    def tick(_widget, clock) -> bool:
        now = clock.get_frame_time()
        passed = min(0.05, (now - run["last"]) / 1e6) if run["last"] else 0.008
        run["last"], going = now, False
        for axis, way in ways.items():
            spot = spots[axis]()
            low = spot.get_lower()
            place = way.step(spot.get_value(), low, max(low, spot.get_upper() - spot.get_page_size()), passed)
            if place is not None:
                spot.set_value(place)
                way.set = way.set if way.set is None else spot.get_value()
                going = going or way.goal is not None
        if not going:
            run.update(tick=0, last=0)
        return going

    def go() -> None:
        if not run["tick"]:
            run["tick"] = scroller.add_tick_callback(tick)

    def turned(control, dx, dy) -> bool:
        keys = control.get_current_event_state()
        if keys & Gdk.ModifierType.CONTROL_MASK:
            return False
        wheel = control.get_unit() == Gdk.ScrollUnit.WHEEL
        if wheel and keys & Gdk.ModifierType.SHIFT_MASK and not dx:
            dx, dy = dy, 0.0
        # Fingers never move in a straight line: the way they start is the way it goes.
        axis = run["axis"] if run["axis"] and not wheel else "x" if abs(dx) > abs(dy) else "y"
        if not wheel and (dx or dy):
            run["axis"] = axis
        by = dx if axis == "x" else dy
        if not room(scroller, axis) or inside(axis):
            return False
        at = spots[axis]().get_value()
        if wheel:
            ways[axis].wheel(at, by * step)
        else:
            ways[axis].fingers(at, by, GLib.get_monotonic_time() / 1e6)
        go()
        return True

    def left(_control) -> None:
        axis, run["axis"] = run["axis"], None
        if axis and ways[axis].goal is not None:
            ways[axis].leave(spots[axis]().get_value(), GLib.get_monotonic_time() / 1e6)
        elif axis and ways[axis].lately:
            ways[axis].leave(spots[axis]().get_value(), GLib.get_monotonic_time() / 1e6)
            go()

    control = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.BOTH_AXES,
                                        propagation_phase=Gtk.PropagationPhase.CAPTURE)
    control.connect("scroll-begin", lambda *_: run.update(axis=None))
    control.connect("scroll", turned)
    control.connect("scroll-end", left)
    scroller.add_controller(control)
    pointer = Gtk.EventControllerMotion(propagation_phase=Gtk.PropagationPhase.CAPTURE)
    for name in ("enter", "motion"):
        pointer.connect(name, lambda _c, x, y: run.update(over=(x, y)))
    scroller.add_controller(pointer)


def on_click(widget: Gtk.Widget, act) -> None:
    press = Gtk.GestureClick()
    press.connect("released", lambda *_: act())
    widget.add_controller(press)


def menu_css(t) -> str:
    """Small menus and questions, the same in every window."""
    return f"""
popover > contents {{ font-family: {t.font_ui}; background: {t.bg.alpha(96).css}; color: {t.fg.css}; border: none; border-radius: 18px; padding: 6px;
                      box-shadow: inset 0 0 0 1px {t.rim.css}, 0 10px 30px rgba(0,0,0,0.35); }}
popover > arrow {{ background: transparent; border: none; }}
.pick {{ background: transparent; border: none; box-shadow: none; border-radius: 12px; padding: 8px 12px; min-height: 22px; font-weight: 500;
         font-size: {t.size(14)}; color: {t.fg.css}; }}
.pick .glyph {{ font-size: {t.size(16)}; min-width: 22px; }}
.pick:hover {{ background: {t.hover.css}; }}
.pick:disabled {{ color: {t.faint.css}; }}
.pick.on {{ color: {t.accent.css}; }}
.pick.on .glyph {{ color: {t.accent.css}; }}
.sure {{ font-weight: 600; padding: 8px 12px 2px 12px; }}
.yes, .no {{ border: none; box-shadow: none; border-radius: 12px; padding: 8px 14px; font-weight: 600; min-height: 0; }}
.no {{ background: {t.neg_lo.css}; color: {t.neg.css}; }}
.no:hover {{ background: {t.neg_edge.css}; }}
.yes {{ background: {t.neg.css}; color: {t.on_neg.css}; }}
.yes.pos {{ background: {t.accent.css}; color: {t.on_accent.css}; }}
.yes:hover {{ opacity: 0.88; }}
"""


def answers(yes: str, sure, cancel) -> Gtk.Box:
    """Cancel and the deed, always in this order; Cancel has the focus."""
    box = Gtk.Box(homogeneous=True, spacing=6, margin_top=8, margin_start=4, margin_end=4, margin_bottom=4)
    for title, style, act in (("Cancel", "no", cancel), (yes, "yes", sure)):
        button = Gtk.Button(label=title, css_classes=[style] + (tone(title) if style == "yes" else []))
        button.connect("clicked", lambda _b, a=act: a())
        box.append(button)
    return box


def confirm(beside: Gtk.Widget, question: str, yes: str, act) -> None:
    """Asks once more, right at the button that was pressed."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    box.append(Gtk.Label(label=question, css_classes=["sure"], xalign=0, wrap=True, max_width_chars=32))
    pop = Gtk.Popover(child=box, has_arrow=False, position=Gtk.PositionType.TOP)
    pop.set_parent(beside)
    pop.connect("closed", lambda p: GLib.idle_add(lambda: p.unparent() and False))
    buttons = answers(yes, lambda: (pop.popdown(), act()), pop.popdown)
    box.append(buttons)
    pop.popup()
    buttons.get_first_child().grab_focus()


def glyph(sign: str) -> Gtk.Label:
    return Gtk.Label(label=sign, css_classes=["glyph"])


def pick(sign: str, title: str, act, end: Gtk.Widget | None = None, on: bool = False) -> Gtk.Button:
    """A line of a small menu."""
    inside = Gtk.Box(spacing=12)
    inside.append(glyph(sign))
    inside.append(Gtk.Label(label=title, xalign=0, hexpand=True))
    if end:
        inside.append(end)
    button = Gtk.Button(child=inside, css_classes=["pick"] + (["on"] if on else []), can_focus=False)
    button.connect("clicked", lambda *_: act())
    return button


def strip(pills: list[Gtk.Widget], **how) -> Gtk.Widget:
    """A row of tabs that goes on in a second row instead of past the edge.

    Adw is loaded here alone and never initialised: only its layout is wanted,
    its style sheet would replace the look of these windows."""
    gi.require_version("Adw", "1")
    from gi.repository import Adw
    box = Adw.WrapBox(child_spacing=4, line_spacing=5, halign=Gtk.Align.START, css_classes=["pills", "wrap"], **how)
    for pill in pills:
        box.append(pill)
    return box
