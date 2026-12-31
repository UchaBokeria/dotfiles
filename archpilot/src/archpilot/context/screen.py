"""A picture of what the user sees, without this window in front of it.

`archpilot look` is how a model takes one by itself. When a message plainly
talks about the screen the daemon takes it at once: that saves a round, and it
works for engines that may not run commands.
"""

from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

from .. import compositor, paths

UI = r"class:^(dev\\.archpilot\\.ui)$"

#: Plain talk about what is on the screen. The rice in general is not here: the
#: model decides that by itself, a picture for every "waybar" would be waste.
_SCREEN = re.compile(
    r"\b(my|the|this|current|whole|entire|tv|second|other) (screen|display|monitor|desktop|wallpaper)\b|\bon(-| )?screen\b"
    r"|\b(this|current|active|focused) (window|page|picture|image|dialog|popup)\b"
    r"|\b(do|can) you see\b|\bwhat (am i|i am|i'm) (looking at|seeing)\b|\bscreen ?shot\b"
    r"|\bhow does (it|this|that|my \w+) look\b|\blooks? (off|wrong|weird|ugly|bad|broken|strange)\b"
    r"|ეკრან|დესკტოპ|ფანჯარა(ში|ს|ზე)", re.I)
#: Being asked how to take a screenshot is not being asked for one.
_ABOUT_SHOTS = re.compile(r"\b(how|which|what) .{0,30}(take|make|key|shortcut).{0,30}screen ?shot", re.I)


def wanted(text: str) -> bool:
    return bool(_SCREEN.search(text)) and not _ABOUT_SHOTS.search(text)


def _hide(on: bool) -> None:
    """Fully see-through for the moment of the picture; it keeps its place and the keyboard."""
    for prop, value in (("opacity", "0"), ("opacity_override", "1")) if on else (("opacity", "1"), ("opacity_override", "0")):
        compositor.query("dispatch", f'hl.dsp.window.set_prop({{ prop = "{prop}", value = "{value}", window = "{UI}" }})')


def _windows() -> list[dict]:
    try:
        found = json.loads(compositor.query("clients", "-j") or "[]")
    except ValueError:
        return []
    return [c for c in found if isinstance(c, dict)]


def behind() -> dict:
    """The window the user was in before this one."""
    others = [c for c in _windows() if c.get("class") != "dev.archpilot.ui" and c.get("mapped", True) and not c.get("hidden")]
    return min(others, key=lambda c: c.get("focusHistoryID", 999), default={})


def capture(what: str = "screen") -> Path | None:
    """Takes the picture; None when there is no desktop to look at."""
    target = paths.shot_dir() / f"look-{time.time_ns()}.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    where: list[str] = []
    if what == "window" and (box := behind()):
        where = ["-g", f"{box['at'][0]},{box['at'][1]} {box['size'][0]}x{box['size'][1]}"]
    else:
        try:
            monitors = json.loads(compositor.query("monitors", "-j") or "[]")
        except ValueError:
            monitors = []
        if name := next((m.get("name") for m in monitors if m.get("focused")), ""):
            where = ["-o", name]
    covered = any(c.get("class") == "dev.archpilot.ui" for c in _windows())
    if covered:
        _hide(True)
        time.sleep(0.12)
    try:
        done = subprocess.run(["grim", "-s", "1", *where, str(target)], capture_output=True, timeout=10, env=_env())
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        if covered:
            _hide(False)
    return target if done.returncode == 0 and target.exists() and target.stat().st_size else None


def _env() -> dict:
    import os
    return {**os.environ, **compositor.env()}
