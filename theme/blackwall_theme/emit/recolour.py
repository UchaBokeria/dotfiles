"""Put a borrowed theme's colours on this palette, keeping its shapes.

Sweet (GTK3) and KvMojave (Qt) are complete widget sets with their own navy,
teal and blue written in hundreds of places. Greys become the same step between
our background and text, colours become the accent at the same relative
lightness, and red and yellow stay: they mean error and warning everywhere.
"""

from __future__ import annotations

import re
from functools import lru_cache

from ..color import Colour
from ..tokens import Tokens

HEX = re.compile(r"#[0-9a-fA-F]{6}\b")
RGB = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([0-9.]+)\s*)?\)")

#: Below this OKLCH chroma a colour reads as a grey, tinted or not.
GREY = 0.055
#: Lightness of the borrowed themes' window background; darker is a shadow.
FLOOR = 0.22


def mapped(source: Colour, tokens: Tokens) -> Colour:
    light, chroma, hue = source.oklch
    if chroma < GREY:
        if light < 0.12:
            return source
        step = (light - FLOOR) / (1 - FLOOR)
        return tokens.bg.mix(tokens.fg, step) if step >= 0 else tokens.bg.darken(-step)
    if hue < 115 or hue > 345:
        return source
    accent_light, accent_chroma, accent_hue = tokens.accent.oklch
    return Colour.from_oklch(min(0.95, max(0.15, accent_light + (light - 0.65) * 0.5)),
                             accent_chroma, accent_hue)


def recolour(text: str, tokens: Tokens) -> str:
    @lru_cache(maxsize=None)
    def change(r: int, g: int, b: int) -> Colour:
        return mapped(Colour.parse(f"#{r:02x}{g:02x}{b:02x}"), tokens)

    def hexed(m: re.Match) -> str:
        v = int(m[0][1:], 16)
        return change(v >> 16, v >> 8 & 255, v & 255).hex6

    def rgb(m: re.Match) -> str:
        c = change(*(min(255, int(m[i])) for i in (1, 2, 3)))
        return f"rgba({c.r}, {c.g}, {c.b}, {m[4]})" if m[4] else f"rgb({c.r}, {c.g}, {c.b})"

    return RGB.sub(rgb, HEX.sub(hexed, text))
