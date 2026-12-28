"""The colours the owner chose, over those of the wallpaper.

Settings, Look, keeps them in settings.json as `colours`: {"own": true,
"accent": "#…", …}. They count while `own` is on. A new wallpaper switches it
off (`setwall` calls `blackwall-theme --new-theme`) and leaves the choice there
for the next time. What is not chosen stays the wallpaper's.

They go in before repair.py, so a colour nobody could read is still lightened,
but nothing is exchanged for being grey or for not looking like its name.
"""

from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path

from .color import Colour
from .palette import Palette

ANSI = {"red": 1, "green": 2, "yellow": 3, "blue": 4, "magenta": 5, "cyan": 6}
NAMES = ("accent", "background", "text", *ANSI)


def file() -> Path:
    return Path(os.environ.get("BW_SETTINGS_DIR") or Path.home() / ".local/state/blackwall") / "settings.json"


def chosen() -> dict[str, Colour]:
    """The colours that count now; none while they follow the wallpaper."""
    try:
        kept = json.loads(file().read_text()).get("colours", {})
        if not kept.get("own"):
            return {}
    except (OSError, ValueError, AttributeError):
        return {}
    found = {}
    for name in NAMES:
        try:
            found[name] = Colour.parse(kept[name]).opaque()
        except (KeyError, ValueError, AttributeError):
            continue
    return found


def give_way() -> None:
    """A new theme was chosen: follow it. The choice stays, switched off."""
    try:
        data = json.loads(file().read_text())
        if not data["colours"].pop("own", None):
            return
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return
    fresh = file().with_suffix(".new")
    fresh.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    os.replace(fresh, file())


def apply(palette: Palette, mine: dict[str, Colour]) -> Palette:
    if not mine:
        return palette
    ansi, slots = list(palette.ansi), set()
    bg, fg = mine.get("background", palette.background), mine.get("text", palette.foreground)
    if "background" in mine or "text" in mine:
        # The greys lie between the two, so they have to come along.
        ansi[0], ansi[8] = bg.mix(fg, 0.16), fg.mix(bg, 0.35)
    if "text" in mine:
        ansi[7] = ansi[15] = fg
    for name, slot in ANSI.items():
        if name in mine:
            ansi[slot] = ansi[slot + 8] = mine[name]
            slots |= {slot, slot + 8}
    return replace(palette, background=bg, foreground=fg, cursor=mine.get("text", palette.cursor), ansi=tuple(ansi),
                   # The wallpaper's accent is its color1, which may just have become somebody's red.
                   accent_colour=mine.get("accent", palette.accent), own_accent="accent" in mine, own_slots=frozenset(slots),
                   source=f"{palette.source}, own {', '.join(mine)}")
