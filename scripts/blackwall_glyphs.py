"""One glyph per application, shared by every panel that lists them.

Lives in its own file because blackwall-notify and blackwall-quiet both need
it - the notification rows and the per-application silencing list - and a
second copy is a second thing to forget when an application is added.

Every codepoint here was rendered from SymbolsNerdFont-Regular.ttf and looked
at before being used. Three of the first guesses were wrong in ways nothing
would ever report: f0326 is a hat rather than a camera, f0d0a a boxed hash
rather than a send arrow, and f0b0c a letter E in a box.
"""

from __future__ import annotations

import functools
import re
from pathlib import Path

# One glyph per application, chosen here rather than in the widget: eww has no
# user-defined functions, so the alternative was a ten-branch ternary inside
# the markup, and the widget is meant to render what it is handed.
#
# Matched on a substring so "org.gnome.Nautilus" and "nautilus" land together.
# Everything unrecognised gets a bell, which is honest - it says "a
# notification" without pretending to know the source.
#
# Every codepoint here was rendered from SymbolsNerdFont-Regular.ttf and looked
# at before being used. Three of the first guesses were wrong in ways no error
# would ever report: f0326 is a hat rather than a camera, f0d0a a boxed hash
# rather than a send arrow, and f0b0c - which "blackwall" was using - is a
# letter E in a box.
GLYPHS: list[tuple[tuple[str, ...], str]] = [
    (("flameshot", "grim", "screenshot", "spectacle"), "\U000f0100"),   # camera
    (("spotify", "mpd", "mpv", "vlc", "music"), "\U000f075a"),          # music
    (("discord", "slack", "element", "signal"), "\U000f0b79"),          # chat
    (("telegram",), "\U000f048a"),                                      # send
    (("thunderbird", "mail", "evolution", "geary"), "\U000f01ee"),      # envelope
    (("firefox", "chrome", "chromium", "brave", "zen"), "\U000f059f"),  # globe
    (("volume", "pipewire", "pulse", "audio"), "\U000f057e"),           # speaker
    (("network", "nm-applet", "wifi", "bluetooth"), "\U000f05a9"),      # wifi
    (("blackwall",), "\U000f062e"),                                     # tune / rice
    (("notify-send", "system", "systemd"), "\U000f02fc"),               # info
]
FALLBACK_GLYPH = "\U000f009a"                                            # bell


def glyph_for(app: str) -> str:
    low = (app or "").lower()
    for names, g in GLYPHS:
        if any(n in low for n in names):
            return g
    return FALLBACK_GLYPH


# ---- pictures --------------------------------------------------------------
# For what has no icon of its own: the first rule with a word that is in the
# app's name or the title decides. The pictures are in settings/icons.
OWN = Path(__file__).resolve().parents[1] / "settings/icons/hicolor/scalable/apps"
TOPICS: list[tuple[str, str]] = [
    (r"reminder", "reminders"), (r"archpilot", "archpilot"), (r"claude|codex|opencode|local ai|ollama", "ai"),
    (r"password|sudo|bitwarden|face", "password"), (r"bluetooth", "bluetooth"), (r"vpn|tailscale|wireguard|forti", "vpn"),
    (r"wi-?fi|hotspot", "wifi"), (r"network|internet|connection", "network"), (r"record", "record"),
    (r"screenshot|flameshot|qr code|capture", "screenshot"), (r"clipboard|paste|colour copied", "clipboard"),
    (r"localsend|share|sharing|received", "share"), (r"remote|vnc|remmina", "remote"), (r"dictation|microphone", "microphone"),
    (r"audio|volume|sound|speaker", "sound"), (r"now playing|music|spotify", "music"), (r"battery|charg|power|turbo|silent", "battery"),
    (r"bright", "brightness"), (r"night", "night"), (r"glass|wallpaper|theme|colour", "look"), (r"update|upgrade|package|pacman", "update"),
    (r"clean", "clean"), (r"disk|space|storage", "disk"), (r"temperature|hot\b|fan", "heat"), (r"service|unit|docker|container", "services"),
    (r"session", "session"), (r"calendar|clocks|event", "calendar"), (r"\bgit|pull|repo", "git"), (r"mail", "mail"),
    (r"fail|error|could not|cannot|warning", "warning"), (r"kitty|terminal|tmux|build", "terminal"), (r"notifications", "bell"),
]
# Programs whose process or notification name is not the name of their icon.
ALIASES = {"chrome": "google-chrome", "code": "visual-studio-code", "gjs": "", "whatsapp-linux": "whatsapp", "whatsapp-linux-": "whatsapp", "electron": "",
           "nvim": "nvim", "signal": "signal-desktop", "cursor": "cursor", "thunar": "thunar", "steamwebhelper": "steam",
           "telegram-desktop": "telegram", "soffice.bin": "libreoffice-main", "java": "java", "studio": "android-studio"}
PLACES = [Path.home() / ".local/share/icons/hicolor", Path("/usr/share/icons/Papirus/64x64"), Path("/usr/share/icons/Papirus/48x48"),
          Path("/usr/share/icons/hicolor/scalable"), Path("/usr/share/icons/hicolor/128x128"), Path("/usr/share/icons/hicolor/256x256"),
          Path("/usr/share/icons/hicolor/48x48"), Path("/usr/share/pixmaps")]


@functools.lru_cache(maxsize=512)
def themed(name: str) -> str:
    """The file of an icon theme's picture, or nothing."""
    if not re.fullmatch(r"[\w.+-]+", name) or name.startswith("."):
        return ""
    if (own := OWN / f"{name}.svg").exists():
        return str(own)
    for place in PLACES:
        for folder in ("apps", "devices", "status", "categories", ""):
            for kind in (".svg", ".png"):
                found = place / folder / (name + kind)
                if found.is_file():
                    return str(found)
    return ""


def program_icon(name: str) -> str:
    low = name.lower().removesuffix(".desktop")
    for one in (ALIASES.get(low, low), low.split(" ")[0], low.replace(" ", "-"), low.rsplit(".", 1)[-1]):
        if one and (found := themed(one)):
            return found
    return ""


def process_icon(name: str) -> str:
    """The same for a running process, whose name says less."""
    topic = next((picture for words, picture in TOPICS if re.search(words, name, re.I)), "processor")
    return program_icon(name) or str(OWN / f"blackwall-{topic}.svg")


def icon_for(app: str, title: str = "", icon: str = "") -> str:
    """A picture for a notification: its own, its topic's, its program's, or a bell."""
    icon = icon.removeprefix("file://")
    if icon.startswith("/") and Path(icon).is_file():
        return icon
    if icon and not icon.startswith("/") and not icon.startswith("dialog-") and (found := themed(icon)):
        return found
    ours = app.lower() in ("", "blackwall", "notify-send", "kitty")
    for text in ((title, app) if ours else (app,)):
        for words, name in TOPICS:
            if text and re.search(words, text, re.I):
                return str(OWN / f"blackwall-{name}.svg")
    return program_icon(app) or str(OWN / "blackwall-bell.svg")
