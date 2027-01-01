"""Small things over everything else, drawn by the process of the menus.

spot: a short menu where the click was.   {"title", "items": [{"glyph", "name", "value", "danger", "sure"}]}
sure: one question there; ends with 0 for yes. {"title", "about", "yes"}
form: fields in the middle; gives them as JSON.  {"title", "about", "yes", "fields": [{"key", "name", "hint", "value", "must"}]}
card: a picture or a secret in the middle.  {"title", "about", "picture" (PNG, base64), "secret"}
"""
from __future__ import annotations

import base64
import json

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402
from gi.repository import Gtk4LayerShell as Layer  # noqa: E402

from .kit import answers, glyph, pick  # noqa: E402
from .screen import active  # noqa: E402

KINDS = ("spot", "sure", "form", "card")


def css(t) -> str:
    return f"""
.spot {{ backdrop-filter: blur(24px); background: linear-gradient(158deg, {t.glass_hi.css}, {t.glass.css} 45%, {t.glass_lo.css}); border-radius: 18px; padding: 6px;
         box-shadow: inset 0 0 0 1px {t.rim.css}, inset 0 1px 0 {t.rim_top.css}; animation: come 170ms cubic-bezier(0.32, 0.72, 0, 1); }}
.spot .top {{ font-weight: 600; font-size: {t.size(13)}; color: {t.muted.css}; padding: 7px 12px 5px 12px; }}
.spot .pick:focus {{ background: {t.accent_lo.css}; box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.spot .pick.danger, .spot .pick.danger .glyph {{ color: {t.neg.css}; }}
.spot.big {{ border-radius: 26px; padding: 24px 28px; }}
.spot.big .name {{ font-size: {t.size(19)}; font-weight: 700; }}
.spot.big .sub {{ color: {t.muted.css}; }}
.spot .paper {{ background: #ffffff; border-radius: 18px; padding: 14px; }}
.spot .label {{ font-size: {t.size(13)}; font-weight: 600; color: {t.muted.css}; margin: 0 4px 5px 4px; }}
.spot .entry {{ background: {t.sunken_deep.css}; color: {t.fg.css}; border-radius: 12px; padding: 7px 14px; min-height: 24px; min-width: 330px;
                box-shadow: inset 0 0 0 1px {t.edge.css}; transition: box-shadow 200ms; }}
.spot .entry:focus-within {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
.spot .entry.wrong {{ box-shadow: inset 0 0 0 1px {t.bad_edge.css}; }}
.spot .entry placeholder {{ color: {t.faint.css}; }}
.spot .secret {{ background: {t.sunken_deep.css}; border-radius: 999px; padding: 5px 6px 5px 18px; box-shadow: inset 0 0 0 1px {t.edge.css};
                 font-family: {t.font_mono}; font-size: {t.size(15)}; }}
"""


class Spot(Gtk.Window):
    def __init__(self, app, asked: dict, reply):
        super().__init__(application=app, css_classes=["menu"], decorated=False)
        self.asked, self.reply, self.answered = asked, reply, False
        Layer.init_for_window(self)
        self.screen = active()
        Layer.set_monitor(self, self.screen)
        # A card holds a password: its own name keeps it out of a shared screen (rules.lua).
        Layer.set_namespace(self, "bw_secret" if asked.get("layout") == "card" else "bw_launcher")
        Layer.set_layer(self, Layer.Layer.OVERLAY)
        Layer.set_exclusive_zone(self, -1)
        Layer.set_keyboard_mode(self, Layer.KeyboardMode.EXCLUSIVE)
        for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(self, edge, True)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["spot"])
        whole = Gtk.Box()
        whole.append(self.box)
        self.set_child(whole)
        if asked["layout"] in ("card", "form"):
            self.card() if asked["layout"] == "card" else self.form()
            self.box.set_hexpand(True)
        else:
            self.lines() if asked["layout"] == "spot" else self.question(asked["title"], asked.get("about", ""), asked.get("yes", "Yes"), "yes")
            self.place()
        away = Gtk.GestureClick(button=0)
        away.connect("released", self.outside)
        whole.add_controller(away)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.connect("close-request", lambda *_: self.answer(1) or False)

    def place(self) -> None:
        """Beside the pointer, and always whole on the screen."""
        screen = self.screen.get_geometry()
        x, y = (int(v) for v in self.asked.get("at") or (screen.width // 2, screen.height // 2))      # counted from this screen's corner
        _, wide, _, _ = self.box.measure(Gtk.Orientation.HORIZONTAL, -1)
        _, high, _, _ = self.box.measure(Gtk.Orientation.VERTICAL, wide)
        self.box.set_halign(Gtk.Align.START)
        self.box.set_valign(Gtk.Align.START)
        # To the left of a pointer in the right half, so the click stays in view.
        left = x - wide + 14 if x > screen.width / 2 else x - 14
        self.box.set_margin_start(max(10, min(left, screen.width - wide - 10)))
        self.box.set_margin_top(max(10, min(y + 10, screen.height - high - 10)))

    # ---- a menu --------------------------------------------------------------
    def lines(self) -> None:
        self.box.set_size_request(250, -1)
        if self.asked.get("title"):
            self.box.append(Gtk.Label(label=self.asked["title"], css_classes=["top"], xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=28))
        first = None
        for one in self.asked.get("items", []):
            line = pick(one.get("glyph", ""), one["name"], lambda o=one: self.chosen(o))
            line.set_can_focus(True)
            if one.get("danger"):
                line.add_css_class("danger")
            self.box.append(line)
            first = first or line
        if first:
            first.grab_focus()

    def chosen(self, one: dict) -> None:
        if not one.get("sure"):
            self.answer(0, one["value"])
            return
        while child := self.box.get_first_child():
            self.box.remove(child)
        self.question(one["sure"], "", one.get("yes", one["name"]), one["value"])

    def question(self, words: str, about: str, yes: str, value: str) -> None:
        self.box.append(Gtk.Label(label=words, css_classes=["sure"], wrap=True, max_width_chars=26, xalign=0))
        if about:
            self.box.append(Gtk.Label(label=about, css_classes=["top"], wrap=True, max_width_chars=34, xalign=0))
        buttons = answers(yes, lambda: self.answer(0, value), lambda: self.answer(1))
        self.box.append(buttons)
        buttons.get_first_child().grab_focus()

    # ---- a form ----------------------------------------------------------------
    def form(self) -> None:
        self.head()
        fields = []

        def done(*_) -> None:
            missing = [text for one, text in fields if one.get("must") and not text.get_text().strip()]
            for _one, text in fields:
                (text.add_css_class if text in missing else text.remove_css_class)("wrong")
            if missing:
                missing[0].grab_focus()
            else:
                self.answer(0, json.dumps({one["key"]: text.get_text().strip() for one, text in fields}))
        for one in self.asked.get("fields", []):
            part = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            part.append(Gtk.Label(label=one["name"], css_classes=["label"], xalign=0))
            text = Gtk.Text(css_classes=["entry"], text=one.get("value", ""), placeholder_text=one.get("hint", ""))
            text.connect("activate", done)
            part.append(text)
            self.box.append(part)
            fields.append((one, text))
        buttons = answers(self.asked.get("yes", "Save"), done, lambda: self.answer(1))
        buttons.get_last_child().add_css_class("pos")
        self.box.append(buttons)
        if fields:
            fields[0][1].grab_focus()

    def head(self) -> None:
        self.box.add_css_class("big")
        self.box.set_spacing(14)
        self.box.set_halign(Gtk.Align.CENTER)
        self.box.set_valign(Gtk.Align.CENTER)
        self.box.append(Gtk.Label(label=self.asked.get("title", ""), css_classes=["name"], ellipsize=Pango.EllipsizeMode.END, max_width_chars=30))
        if self.asked["layout"] == "form" and self.asked.get("about"):
            self.box.append(Gtk.Label(label=self.asked["about"], css_classes=["sub"], justify=Gtk.Justification.CENTER, wrap=True, max_width_chars=44))

    # ---- a card ----------------------------------------------------------------
    def card(self) -> None:
        self.head()
        if self.asked.get("picture"):
            texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(base64.b64decode(self.asked["picture"])))
            picture = Gtk.Picture(paintable=texture, content_fit=Gtk.ContentFit.CONTAIN)
            picture.set_size_request(300, 300)
            paper = Gtk.Box(css_classes=["paper"], halign=Gtk.Align.CENTER)
            paper.append(picture)
            self.box.append(paper)
        if self.asked.get("about"):
            self.box.append(Gtk.Label(label=self.asked["about"], css_classes=["sub"], justify=Gtk.Justification.CENTER, wrap=True, max_width_chars=40))
        if secret := self.asked.get("secret"):
            row = Gtk.Box(css_classes=["secret"], spacing=2)
            text = Gtk.Label(label="•" * 12, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
            row.append(text)

            def look(button) -> None:
                hidden = text.get_label() != secret
                text.set_label(secret if hidden else "•" * 12)
                button.set_child(glyph("󰈉" if hidden else "󰈈"))

            def copy(button) -> None:
                hint = Gdk.ContentProvider.new_for_bytes("x-kde-passwordManagerHint", GLib.Bytes.new(b"secret"))
                self.get_clipboard().set_content(Gdk.ContentProvider.new_union([hint, Gdk.ContentProvider.new_for_value(secret)]))
                button.set_child(glyph("󰄬"))
            for sign, tip, act in (("󰈈", "Show or hide", look), ("󰆏", "Copy", copy)):
                button = Gtk.Button(child=glyph(sign), css_classes=["tool"], tooltip_text=tip)
                button.connect("clicked", act)
                row.append(button)
            self.box.append(row)

    # ---- both --------------------------------------------------------------------
    def key(self, _c, key, _code, _state) -> bool:
        if key == Gdk.KEY_Escape:
            self.answer(1)
            return True
        if self.asked["layout"] != "form" and key in (Gdk.KEY_Down, Gdk.KEY_Up, Gdk.KEY_j, Gdk.KEY_k):
            self.child_focus(Gtk.DirectionType.TAB_FORWARD if key in (Gdk.KEY_Down, Gdk.KEY_j) else Gtk.DirectionType.TAB_BACKWARD)
            return True
        return False

    def outside(self, _g, _n, x, y) -> None:
        ok, box = self.box.compute_bounds(self.get_child())
        if ok and not (box.get_x() <= x <= box.get_x() + box.get_width() and box.get_y() <= y <= box.get_y() + box.get_height()):
            self.answer(1)

    def answer(self, code: int, text: str = "") -> None:
        if not self.answered:
            self.answered = True
            self.reply(code, text)
            self.destroy()
