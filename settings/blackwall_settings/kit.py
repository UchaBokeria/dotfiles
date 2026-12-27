"""Pieces every window of the rice shares: a wheel that glides, icons, small widgets."""
from __future__ import annotations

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
    box = Adw.WrapBox(child_spacing=2, line_spacing=2, halign=Gtk.Align.START, css_classes=["pills", "wrap"], **how)
    for pill in pills:
        box.append(pill)
    return box
