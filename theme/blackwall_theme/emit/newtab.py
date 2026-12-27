"""The new tab page of Chrome and Brave: the wallpaper behind glass, the time, and the sites used most.

A page of our own because neither browser can make its own one follow a palette.
It loads nothing from the network: pictures of sites come from the browser's store.
"""

from __future__ import annotations

import base64
import hashlib
from html import escape

from ..tokens import Tokens

CLOCK = """
const time = document.querySelector("time"), day = document.querySelector("p");
function tick() {
  const now = new Date();
  time.textContent = now.toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", hour12: false});
  day.textContent = now.toLocaleDateString("en-GB", {weekday: "long", day: "numeric", month: "long"});
  setTimeout(tick, 60050 - now % 60000);
}
tick();
"""


def tile(url: str, name: str, icon: bytes) -> str:
    if icon:
        art = f'<img alt="" src="data:image/png;base64,{base64.b64encode(icon).decode()}">'
    else:
        art = f"<b>{escape(name[:1].upper())}</b>"
    return f'<a href="{escape(url)}"><i>{art}</i><span>{escape(name)}</span></a>'


def page(tokens: Tokens, picture: str = "", sites: list[tuple[str, str, bytes]] = ()) -> str:
    t = tokens
    allowed = base64.b64encode(hashlib.sha256(CLOCK.encode()).digest()).decode()
    behind = f'url("{escape(picture)}") center / cover, ' if picture else ""
    tiles = "".join(tile(*site) for site in sites if site[0].startswith(("https://", "http://")))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>New Tab</title>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data: file:; style-src 'unsafe-inline'; script-src 'sha256-{allowed}'">
<style>
html {{ height: 100%; background: {behind}{t.bg.hex6}; }}
body {{ margin: 0; min-height: 100%; box-sizing: border-box; padding: 40px 24px 12vh; display: flex; flex-direction: column;
       align-items: center; justify-content: center; font-family: {t.font_ui}; color: {t.fg.css};
       background: linear-gradient(158deg, {t.bg.alpha(52).css}, {t.bg.alpha(70).css}); }}
time {{ font-size: clamp(64px, 11vw, 128px); font-weight: 600; letter-spacing: -0.04em; line-height: 1; font-variant-numeric: tabular-nums; }}
p {{ margin: 12px 0 44px; font-size: 18px; color: {t.muted.css}; }}
nav {{ display: flex; flex-wrap: wrap; justify-content: center; gap: 6px; max-width: 620px; padding: 14px; border-radius: 22px;
      background: linear-gradient(180deg, {t.raised_hi.css}, {t.raised_lo.css}); box-shadow: inset 0 0 0 1px {t.edge.css}; }}
nav:empty {{ display: none; }}
a {{ width: 112px; padding: 12px 4px 10px; border-radius: 18px; text-align: center; text-decoration: none; color: {t.fg.css};
    transition: background 200ms cubic-bezier(0.32, 0.72, 0, 1); }}
a:hover, a:focus-visible {{ background: {t.hover.css}; outline: none; }}
a:focus-visible {{ box-shadow: inset 0 0 0 1px {t.accent_edge.css}; }}
i {{ display: grid; place-items: center; width: 48px; height: 48px; margin: 0 auto 8px; border-radius: 999px;
    background: {t.sunken.css}; box-shadow: inset 0 0 0 1px {t.edge.css}; font-style: normal; }}
img {{ width: 26px; height: 26px; }}
b {{ color: {t.accent.css}; font-size: 20px; }}
span {{ display: block; padding: 0 6px; font-size: 13px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
@media (max-height: 460px) {{ nav {{ display: none; }} }}
</style></head>
<body><time></time><p></p><nav>{tiles}</nav><script>{CLOCK}</script></body></html>
"""
