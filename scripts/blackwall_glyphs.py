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
    (("spotify", "mpd", "mpv", "vlc", "g4music", "gapless", "cine", "music"), "\U000f075a"),          # music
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


# What runs, by the start of its process name: how people call it, and its picture.
# No picture = the one of the program of that name.
RUNNING: list[tuple[str, str, str]] = [
    (r"hyprland|start-hyprland", "Hyprland", "hyprland"), (r"chrome|headless-shell", "Google Chrome", ""), (r"brave", "Brave", ""),
    (r"code$", "VS Code", ""), (r"cursor", "Cursor", ""), (r"claude", "Claude Code", "claude"), (r"codex", "Codex", "ai"),
    (r"opencode", "opencode", "ai"), (r"ollama", "Ollama", "ollama"), (r"archpilot", "ArchPilot", "archpilot"),
    (r"kitty|kitten", "Terminal", ""), (r"tmux", "tmux", "tmux"), (r"nvim", "Neovim", ""), (r"vim", "Vim", "vim"), (r"fish", "Fish shell", "fish"),
    (r"(ba|z|da)?sh$", "Shell scripts", "bash"), (r"python", "Python", "python"), (r"node|npm|npx|esbuild|tsserver", "Node", "node"), (r"bunx?$", "Bun", "bun"),
    (r"deno", "Deno", "deno"), (r"java$|gradle|kotlin", "Java", "java"), (r"studio", "Android Studio", ""), (r"adb$|scrcpy", "Android tools", "plug"),
    (r"go$|gopls", "Go", "go"), (r"cargo|rustc|rust-analyzer", "Rust", "rust"), (r"cmake|make$|ninja|cc1|ld$|gcc|clang", "Compiler", "cmake"), (r"git", "Git", "git"),
    (r"dockerd|docker|containerd|runc", "Docker", "docker"), (r"postgres", "PostgreSQL", "postgres"), (r"redis|valkey", "Redis", "redis"),
    (r"nginx", "nginx", "nginx"), (r"traefik", "Traefik", "traefik"), (r"mysqld|mariadbd", "MySQL", "mysql"), (r"mongod", "MongoDB", "mongodb"),
    (r"grafana", "Grafana", "grafana"), (r"mailpit", "Mailpit", "mail"), (r"weed|minio", "File store", "folder"),
    (r"waybar|cava", "Bar", "bar"), (r"eww", "Panels", "panels"), (r"awww|swww|hyprpaper", "Wallpaper", "wallpaper"), (r"swaync|mako", "Notifications", "bell"),
    (r"hyprlock|swaylock", "Lock screen", "password"), (r"hypridle", "Idle watch", "idle"), (r"hyprsunset", "Night light", "night"),
    (r"blackwall|hyprctl", "Rice", "look"), (r"wl-(paste|copy|clip)|cliphist", "Clipboard", "clipboard"), (r"wayvnc|remmina|x11vnc|krdc", "Remote screen", "remote"),
    (r"flameshot|grim|slurp|satty", "Screenshots", "screenshot"), (r"wf-recorder|gpu-screen|obs", "Screen recording", "record"),
    (r"xwayland|xorg|x$|xsettingsd", "Support for older apps", "window"), (r"xdg-|dconf|gsettings|gvfs|fusermount|at-spi|glycin|zenity", "Desktop services", "window"),
    (r"pipewire|wireplumber|rtkit|easyeffects", "Sound", "sound"), (r"playerctl|mpris", "Media keys", "music"), (r"spotify", "Spotify", ""), (r"mpv", "mpv", ""),
    (r"networkmanager|wpa_supplicant|nm-|dnsmasq|systemd-resolve|iwd", "Network", "wifi"), (r"bluetooth|obexd|blueman", "Bluetooth", "bluetooth"),
    (r"tailscale", "Tailscale", "tailscale"), (r"wg-|wireguard", "WireGuard", "wireguard"), (r"openforti|fct|forti", "Work VPN", "vpn"),
    (r"syncthing", "Syncthing", "syncthing"), (r"localsend", "LocalSend", ""), (r"kdeconnect", "KDE Connect", ""), (r"ssh|sftp", "Remote login", "ssh"),
    (r"signal", "Signal", ""), (r"whatsapp", "WhatsApp", ""), (r"telegram", "Telegram", ""), (r"steam|gameoverlay|gamemode|wine|proton", "Steam and games", ""),
    (r"obsidian", "Obsidian", ""), (r"soffice|libreoffice", "LibreOffice", ""), (r"thunar", "Files", ""), (r"figma", "Figma", ""),
    (r"polkit|gnome-keyring|kwalletd|ksecretd|sudo|pam|\(sd-pam", "Passwords", "password"), (r"gpg|dirmngr|scdaemon|keyboxd|pinentry", "Encryption keys", "gpg"),
    (r"sddm|agetty|login", "Login", "login"), (r"dbus", "Messages between programs", "bus"), (r"systemd|init$", "System services", "systemd"),
    (r"asus", "ASUS keys and fans", "asus"), (r"power-prof|upowerd|thermald", "Power", "battery"), (r"udisks|boltd|udev|fwupd", "Disks and devices", "disk"),
    (r"clamd|freshclam", "Virus scanner", "vpn"), (r"libvirt|qemu|virt", "Virtual machines", "window"), (r"cups", "Printing", "script"),
    (r"nvidia|nv_", "NVIDIA driver", "nvidia"), (r"k(ded|activity|unified|win|io)", "KDE services", "kde"), (r"pacman|paru|yay|makepkg", "Updates", "update"),
    (r"b?htop|btop", "btop", ""), (r"(sleep|cat|tail|sort|ps|awk|sed|grep|jq|curl|timeout|tr|uniq|head|rg|fd|find|tee|xargs|env)$", "Small commands", "script"),
]


@functools.lru_cache(maxsize=1024)
def running(name: str) -> tuple[str, str]:
    """(what to call a process, its picture)."""
    for words, called, picture in RUNNING:
        if re.match(words, name, re.I):
            return called, str(OWN / f"blackwall-{picture}.svg") if picture else program_icon(name) or program_icon(called) or str(OWN / "blackwall-window.svg")
    topic = next((picture for words, picture in TOPICS if re.search(words, name, re.I)), "")
    return name[:1].upper() + name[1:], program_icon(name) or str(OWN / f"blackwall-{topic or 'services'}.svg")


# Programs that come without an icon worth looking at, by their .desktop name.
PICTURES = {
    "hyprshot-gui": "screenshot", "org.flameshot.flameshot": "screenshot", "satty": "screenshot", "cmake-gui": "cmake", "htop": "htop", "btop": "processor",
    "qt6ct": "qt", "qt5ct": "qt", "assistant": "qt", "designer": "qt", "linguist": "qt", "qdbusviewer": "qt", "kvantummanager": "look",
    "lstopo": "processor", "qv4l2": "camera", "qvidcap": "camera", "xgps": "map", "xgpsspeed": "map", "nm-connection-editor": "network",
    "nm-applet": "network", "blueman-manager": "bluetooth", "blueman-adapters": "bluetooth", "org.pulseaudio.pavucontrol": "sound", "pavucontrol": "sound",
    "rofi": "search", "rofi-theme-selector": "look", "xterm": "terminal", "uxterm": "terminal", "x11vnc": "remote", "blackwall-pc-desktop": "remote",
    "thunar-bulk-rename": "folder", "thunar-settings": "folder", "avahi-discover": "network", "bssh": "ssh", "bvnc": "remote", "cups": "script",
    "forticlient": "vpn", "xdvi": "script", "fluid1.3": "panels", "vim": "vim", "scrcpy-console": "plug", "scrcpy": "plug", "java": "java",
}


def picture_for(name: str) -> str:
    """Our own picture for a .desktop name or window class, or nothing."""
    low = name.lower().removesuffix(".desktop")
    found = PICTURES.get(low) or ("java" if re.match(r"(java|jconsole|jshell|javaws|policytool)\b", low) else "")
    return str(OWN / f"blackwall-{found}.svg") if found else ""


def icon_for(app: str, title: str = "", icon: str = "") -> str:
    """A picture for a notification: its own, its topic's, its program's, or a bell."""
    icon = icon.removeprefix("file://")
    if icon.startswith("/") and Path(icon).is_file():
        return icon
    if own := picture_for(app):
        return own
    if icon and not icon.startswith("/") and not icon.startswith("dialog-") and (found := themed(icon)):
        return found
    ours = app.lower() in ("", "blackwall", "notify-send", "kitty")
    for text in ((title, app) if ours else (app,)):
        for words, name in TOPICS:
            if text and re.search(words, text, re.I):
                return str(OWN / f"blackwall-{name}.svg")
    return program_icon(app) or str(OWN / "blackwall-bell.svg")
