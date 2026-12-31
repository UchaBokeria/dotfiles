"""A compact description of this machine, for the system prompt.

Kept deliberately small. It rides in `--append-system-prompt`, which sits in the
prompt-cached prefix, so it is paid for once per session rather than per turn -
but a long block still crowds the real instructions and dilutes them. The bar
for a line here is: the model would otherwise guess wrong, and guessing wrong
costs a tool call.

Versions are read live rather than hardcoded so this cannot go stale.
"""

from __future__ import annotations

import platform
import shutil
import subprocess
from pathlib import Path

from .. import paths


def _version(binary: str, *args: str) -> str:
    if not shutil.which(binary):
        return ""
    try:
        out = subprocess.run([binary, *args], capture_output=True, text=True,
                             timeout=3, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    text = (out.stdout or out.stderr).strip().splitlines()
    if not text:
        return ""
    import re
    found = re.search(r"\d+\.\d+(\.\d+)?", text[0])
    return found.group(0) if found else ""


def _present(*names: str) -> list[str]:
    return [n for n in names if shutil.which(n)]


def _model() -> str:
    """Laptop or PC: only there do the battery, the lid and two graphics cards matter."""
    try:
        name = Path("/sys/class/dmi/id/product_name").read_text().strip()
    except OSError:
        return ""
    battery = any(Path("/sys/class/power_supply").glob("BAT*"))
    return f"{name} ({'laptop' if battery else 'desktop PC'}). " if name else ""


def describe() -> str:
    hypr = _version("hyprctl", "version")
    eww = _version("eww", "--version")
    tools = _present("wallust", "swaync", "waybar", "rofi", "kitty", "hyprlock",
                     "hypridle", "thunar", "nvim", "tmux", "fish")

    return f"""\
<machine>
{_model()}Arch Linux, kernel {platform.release()}, Wayland/Hyprland {hypr or "?"}. Shell: fish.
Rice lives in {paths.DOTFILES} (git repo, "blackwall"), symlinked into ~/.config.
  hypr/lua/  the live config (hyprland.lua loads it; keybinds/rules/glass/env/settings/animations).
    Lua: `hyprctl dispatch` takes an hl.dsp.… expression, never legacy .conf syntax.
    The old hypr/hyprland.conf + configs/ tree is a login fallback only.
  eww/  eww {eww or "?"} panels: control centre, network, sound, battery, calendar, clocks.
  waybar/  bar (variants via waybar/variant) + modules/*.json + style.css
  rofi/  launchers under rofi/blackwall/ sharing the generated rofi/shared/blackwall.rasi
  swaync/  notification daemon   fish/  kitty/  nvim/  tmux/  wallpapers/
  settings/  our own GTK apps   scripts/  blackwall-* programs   theme/blackwall_theme/  token generator
Theme tokens come from theme/blackwall-theme (tokens.py is the source of truth) and follow the
wallpaper; generated token files are outputs. NEVER hardcode colours/radii.
Windows sit in a sideways scrolling row per workspace; SUPER is the main key:
  SUPER+Return terminal, W close, V float in the middle/tile, B full screen, 1-0 workspace,
  SHIFT+1-0 send window there, S or F1-F12 hidden workspaces, CTRL+J/K other screen, ` this chat,
  N screenshot, O copy text off the screen, SHIFT+O translate it, SUPER+M System (health, processes).
What a person would click, before editing files:
  `blackwall-settings PAGE` (look display windows input keys net sound notify apps clock start power),
  `setwall FILE` wallpaper and colours, `blackwall-quiet dnd on|off`, `blackwall-selftest` checks the rice.
How anything here works is in docs/cheatsheet.md (long): grep its `## ` headings, read only that part.
All shortcuts: hypr/lua/keybinds.lua.
Present: {", ".join(tools)}.
Prefer hyprctl/systemctl --user/pacman. Edits under the rice are git-tracked and
auto-committed, so they are revertable; edits elsewhere are not.
</machine>"""
