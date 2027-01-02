"""~/.config/blackwall/webui.css - the colours of this laptop's Open WebUI.

Only values. What is glass and what is round is written by hand in ~/ai/page/glass.css,
which ai-gateway hands to the page together with this file and the blurred wallpaper.
Open WebUI mixes all its greys from --app-bg and --app-fg, so those two carry the palette
into every corner of it, also into parts a later version adds.
"""

from __future__ import annotations

from ..tokens import Tokens
from . import header


def webui(tokens: Tokens) -> str:
    t = tokens
    values = {
        "bg": t.bg.hex6, "fg": t.fg.hex6, "accent": t.accent.hex6, "on-accent": t.on_accent.hex6, "link": t.link.hex6,
        "warn": t.warn.hex6, "bad": t.bad.hex6, "good": t.good.hex6,
        "muted": t.muted.css, "faint": t.faint.css,
        "glass-hi": t.glass_hi.css, "glass": t.glass.css, "glass-lo": t.glass_lo.css,
        "veil": t.bg.alpha(34).css, "veil-deep": t.bg.alpha(52).css, "solid": t.bg.alpha(90).css,
        "rim": t.rim.css, "rim-top": t.rim_top.css, "edge": t.edge.css,
        "raised-hi": t.raised_hi.css, "raised-lo": t.raised_lo.css, "sunken": t.sunken.css, "hover": t.hover.css,
        "accent-lo": t.accent_lo.css, "accent-edge": t.accent_edge.css, "font": t.font_ui,
    }
    return header(tokens=tokens) + ":root {\n" + "".join(f"  --bw-{k}: {v};\n" for k, v in values.items()) + "}\n"
