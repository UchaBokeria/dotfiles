"""Pieces every window of the rice shares: a wheel that glides, icons, small widgets."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

EASE = "cubic-bezier(0.32, 0.72, 0, 1)"


def glide(scroller: Gtk.ScrolledWindow, step: float = 110) -> None:
    """Let a mouse wheel move the page smoothly. GTK jumps a whole step per
    notch; a touchpad already moves by the pixel and keeps GTK's own handling."""
    aim = {"to": None, "tick": 0, "last": 0}

    def tick(_widget, clock) -> bool:
        spot = scroller.get_vadjustment()
        now = clock.get_frame_time()
        passed = min(0.05, (now - aim["last"]) / 1e6) if aim["last"] else 0.016
        aim["last"] = now
        left = aim["to"] - spot.get_value()
        if abs(left) < 0.6:
            spot.set_value(aim["to"])
            aim.update(to=None, tick=0, last=0)
            return False
        spot.set_value(spot.get_value() + left * (1 - 2.718 ** (-passed * 16)))
        return True

    def turned(control, _dx, dy) -> bool:
        if control.get_unit() != Gdk.ScrollUnit.WHEEL or control.get_current_event_state() & Gdk.ModifierType.CONTROL_MASK:
            return False
        spot = scroller.get_vadjustment()
        top = max(spot.get_lower(), spot.get_upper() - spot.get_page_size())
        start = aim["to"] if aim["to"] is not None else spot.get_value()
        aim["to"] = min(top, max(spot.get_lower(), start + dy * step))
        if not aim["tick"]:
            aim["tick"] = scroller.add_tick_callback(tick)
        return True

    control = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL,
                                        propagation_phase=Gtk.PropagationPhase.CAPTURE)
    control.connect("scroll", turned)
    scroller.add_controller(control)


def on_click(widget: Gtk.Widget, act) -> None:
    press = Gtk.GestureClick()
    press.connect("released", lambda *_: act())
    widget.add_controller(press)
