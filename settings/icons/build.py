"""Draw the rice's icons: a Nerd Font sign in white on a coloured, rounded tile.

    uv run --with fonttools python settings/icons/build.py [FOLDER OF simple-icons]

With the folder of the npm package simple-icons (CC0) it also draws the logos of
programs that bring no icon, or an ugly one.
"""
import json
import re
import sys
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
    "mail": (0xF01EE, BLUE), "terminal": (0xF018D, GREY), "session": (0xF06AD, BLUE),
    "brightness": (0xF00E0, ORANGE), "processor": (0xF061A, TEAL), "systemd": (0xF08D6, GREEN), "ssh": (0xF08A9, GREY),
    "bar": (0xF1513, PURPLE), "panels": (0xF056E, PURPLE), "wallpaper": (0xF02E9, PINK), "idle": (0xF04B2, PURPLE),
    "bus": (0xF04E1, TEAL), "graphics": (0xF08AE, GREEN), "login": (0xF0342, BLUE), "camera": (0xF0567, RED),
    "map": (0xF034E, GREEN), "keyboard": (0xF030C, GREY), "remind": (0xF0020, RED), "search": (0xF0349, BLUE),
    "script": (0xF0BC1, ORANGE), "database": (0xF01BC, BLUE), "window": (0xF05B2, BLUE), "folder": (0xF024B, BLUE),
    "hidden": (0xF0209, GREY), "plug": (0xF06A5, GREEN), "tests": (0xF0668, TEAL), "mouse": (0xF037D, GREY),
    "off": (0xF0425, RED), "restart": (0xF0709, ORANGE), "logout": (0xF0343, TEAL), "sleep": (0xF0904, PURPLE), "lock": (0xF033E, BLUE),
    "hibernate": (0xF0717, BLUE), "server": (0xF048B, TEAL), "recorder": (0xF036C, RED), "photo": (0xF0100, GREY),
    "memory": (0xF035B, PURPLE), "fan": (0xF0210, TEAL), "done": (0xF012C, GREEN), "flash": (0xF0241, ORANGE), "display": (0xF0379, BLUE), "apps": (0xF003B, TEAL), "speed": (0xF04C5, RED), "history": (0xF02DA, GREEN), "health": (0xF05F6, PINK),
    "tools": (0xF1064, ORANGE), "home": (0xF02DC, BLUE), "picker": (0xF020A, PINK), "emoji": (0xF01F5, ORANGE), "website": (0xF059F, TEAL), "shrink": (0xF0615, PURPLE),
}
# picture: (logo in simple-icons, colours; none = the brand's own)
LOGOS = {
    "hyprland": ("hyprland", ("#35e0e6", "#0a86c4")), "linux": ("linux", ("#ffd75e", "#f0a800")), "arch": ("archlinux", None),
    "claude": ("claude", None), "docker": ("docker", None), "postgres": ("postgresql", None), "redis": ("redis", None),
    "nginx": ("nginx", None), "python": ("python", ("#5a9fd4", "#2f669b")), "node": ("nodedotjs", None), "bash": ("gnubash", ("#59636f", "#262d35")),
    "fish": ("fishshell", ("#5bc0eb", "#1e7fb4")), "tmux": ("tmux", None), "ollama": ("ollama", ("#6b7280", "#1f2937")),
    "tailscale": ("tailscale", ("#5b6270", "#23262d")), "java": ("openjdk", ("#f89820", "#d95f0e")), "bun": ("bun", ("#7a5c4f", "#33231c")),
    "cmake": ("cmake", ("#4aa3df", "#064f8c")), "nvidia": ("nvidia", None), "qt": ("qt", None), "gtk": ("gtk", None), "kde": ("kde", None),
    "rust": ("rust", ("#e0825a", "#a13d16")), "go": ("go", None), "syncthing": ("syncthing", None), "gpg": ("gnuprivacyguard", None),
    "wayland": ("wayland", ("#ffd166", "#e8962e")), "vim": ("vim", None), "mysql": ("mysql", None), "mongodb": ("mongodb", None),
    "electron": ("electron", ("#4b5b78", "#222b3c")), "traefik": ("traefikproxy", None), "grafana": ("grafana", None), "htop": ("htop", None),
    "deno": ("deno", ("#5f6671", "#22262c")), "npm": ("npm", None), "git": ("git", None), "wireguard": ("wireguard", None),
    "asus": ("asus", ("#5f6671", "#22262c")),
}


def tile(name: str, colours: tuple[str, str], sign: str, where: str) -> None:
    ink = "#fff" if sum(int(colours[1][i:i + 2], 16) * w for i, w in ((1, .3), (3, .59), (5, .11))) < 205 else "#1b1d22"
    (HERE / f"blackwall-{name}.svg").write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{colours[0]}"/><stop offset="1" stop-color="{colours[1]}"/></linearGradient>
<linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".42"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>
<rect x="8" y="8" width="112" height="112" rx="27" fill="url(#g)"/><rect x="9" y="9" width="110" height="110" rx="26" fill="none" stroke="url(#s)" stroke-width="2"/>
<path transform="{where}" fill="{ink}" d="{sign}"/></svg>
''')


def draw(name: str, code: int, colours: tuple[str, str]) -> None:
    glyphs = FONT.getGlyphSet()
    glyph = glyphs[FONT.getBestCmap()[code]]
    pen, bounds = SVGPathPen(glyphs, ntos=lambda n: f"{n:.0f}"), BoundsPen(glyphs)
    glyph.draw(pen)
    glyph.draw(bounds)
    left, low, right, high = bounds.bounds
    size = 66 / max(right - left, high - low)
    x, y = 64 - (left + right) / 2 * size, 64 + (low + high) / 2 * size
    tile(name, colours, pen.getCommands(), f"translate({x:.2f} {y:.2f}) scale({size:.5f} {-size:.5f})")


def logo(name: str, slug: str, colours, kit: Path) -> None:
    if not colours:
        mark = next(i["hex"] for i in json.loads((kit / "data/simple-icons.json").read_text())
                    if i.get("slug", re.sub(r"[^a-z0-9]", "", i["title"].lower().replace(".", "dot").replace("+", "plus"))) == slug)
        part = [int(mark[i:i + 2], 16) for i in (0, 2, 4)]
        colours = tuple("#" + "".join(f"{round(c + (255 - c) * up if up > 0 else c * (1 + up)):02x}" for c in part) for up in (0.22, -0.12))
    sign = re.search(r' d="([^"]+)"', (kit / "icons" / f"{slug}.svg").read_text())[1]
    tile(name, colours, sign, "translate(31 31) scale(2.75)")


for one, (code, colours) in ICONS.items():
    draw(one, code, colours)
if len(sys.argv) > 1:
    for one, (slug, colours) in LOGOS.items():
        logo(one, slug, colours, Path(sys.argv[1]))
