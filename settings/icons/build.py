"""Draw the rice's icons: a Nerd Font sign in white on a coloured, rounded tile.

    uv run --with fonttools python settings/icons/build.py
"""
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent / "hicolor/scalable/apps"
FONT = TTFont("/usr/share/fonts/TTF/SymbolsNerdFont-Regular.ttf")
BLUE, GREEN, RED, ORANGE = ("#4db5ff", "#0a6ee8"), ("#5fe07c", "#1fa546"), ("#ff7a70", "#e0322a"), ("#ffbe4d", "#f28a0c")
PURPLE, PINK, GREY, TEAL = ("#a98bff", "#6a3ff0"), ("#ff86ad", "#ef2f6a"), ("#97a1af", "#566070"), ("#66dbe0", "#1799ab")
ICONS = {
    "wifi": (0xF05A9, BLUE), "bluetooth": (0xF00AF, BLUE), "vpn": (0xF099D, GREEN), "network": (0xF06F3, BLUE),
    "sound": (0xF057E, PINK), "microphone": (0xF036C, ORANGE), "music": (0xF075A, PINK), "battery": (0xF0079, GREEN),
    "power": (0xF0425, GREY), "screenshot": (0xF0100, PURPLE), "record": (0xF044A, RED), "clipboard": (0xF014D, ORANGE),
    "calendar": (0xF00ED, RED), "bell": (0xF009A, RED), "update": (0xF06B0, BLUE), "warning": (0xF0026, ORANGE),
    "info": (0xF02FD, GREY), "look": (0xF03D8, PURPLE), "remote": (0xF08B9, TEAL), "share": (0xF048A, TEAL),
    "ai": (0xF06A9, ORANGE), "password": (0xF0306, GREY), "disk": (0xF02CA, GREY), "heat": (0xF050F, RED),
    "services": (0xF0493, GREY), "night": (0xF0594, PURPLE), "clean": (0xF00E2, TEAL), "chat": (0xF0B79, GREEN),
    "mail": (0xF01EE, BLUE), "terminal": (0xF018D, GREY), "git": (0xF02A2, ORANGE), "session": (0xF06AD, BLUE),
    "brightness": (0xF00E0, ORANGE), "processor": (0xF061A, TEAL),
}


def draw(name: str, code: int, colours: tuple[str, str]) -> None:
    glyphs = FONT.getGlyphSet()
    glyph = glyphs[FONT.getBestCmap()[code]]
    pen, bounds = SVGPathPen(glyphs, ntos=lambda n: f"{n:.0f}"), BoundsPen(glyphs)
    glyph.draw(pen)
    glyph.draw(bounds)
    left, low, right, high = bounds.bounds
    size = 66 / max(right - left, high - low)
    x, y = 64 - (left + right) / 2 * size, 64 + (low + high) / 2 * size
    (HERE / f"blackwall-{name}.svg").write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{colours[0]}"/><stop offset="1" stop-color="{colours[1]}"/></linearGradient>
<linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".42"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>
<rect x="8" y="8" width="112" height="112" rx="27" fill="url(#g)"/><rect x="9" y="9" width="110" height="110" rx="26" fill="none" stroke="url(#s)" stroke-width="2"/>
<path transform="translate({x:.2f} {y:.2f}) scale({size:.5f} {-size:.5f})" fill="#fff" d="{pen.getCommands()}"/></svg>
''')


for one, (code, colours) in ICONS.items():
    draw(one, code, colours)
