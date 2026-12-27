"""Where a setting lives, and how it is applied.

Only what the owner changed is kept, per machine, in
~/.local/state/blackwall/settings.json. Hyprland options are also written as
Lua to settings.lua beside it, which hyprland.lua loads last, so a choice made
here wins over the rice's own value and survives an update of the rice.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

STATE = Path(os.environ.get("BW_SETTINGS_DIR", Path.home() / ".local/state/blackwall"))
FILE = STATE / "settings.json"
LUA = STATE / "settings.lua"
SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def run(*cmd, timeout: float = 8) -> tuple[bool, str]:
    try:
        done = subprocess.run([str(c) for c in cmd], capture_output=True, text=True,
                              timeout=timeout, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as problem:
        return False, str(problem)
    return done.returncode == 0, (done.stdout or done.stderr).strip()


def script(name: str, *args, timeout: float = 8) -> tuple[bool, str]:
    return run(SCRIPTS / f"blackwall-{name}", *args, timeout=timeout)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_name(path.name + ".new")
    fresh.write_text(text)
    os.replace(fresh, path)


def load() -> dict:
    try:
        data = json.loads(FILE.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(section: str, key: str, value) -> None:
    """Keep one choice; None forgets it."""
    data = load()
    part = data.setdefault(section, {})
    if value is None:
        part.pop(key, None)
    else:
        part[key] = value
    write(FILE, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


# ---- Hyprland ------------------------------------------------------------
OPTION = re.compile(r"[a-z0-9_]+([:.][a-z0-9_]+)+")


def lua(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    out = "".join(c if c.isprintable() and c not in '\\"' else f"\\{ord(c):03d}" if ord(c) < 256 else c
                  for c in str(value))
    return f'"{out}"'


def table(options: dict) -> str:
    """{"input:touchpad:tap_to_click": True} as the nested table hl.config takes."""
    tree: dict = {}
    for name, value in options.items():
        if not OPTION.fullmatch(name):
            raise ValueError(f"not a Hyprland option: {name}")
        *path, leaf = re.split("[:.]", name)
        node = tree
        for step in path:
            node = node.setdefault(step, {})
        node[leaf] = value

    def text(node: dict) -> str:
        return "{ " + ", ".join(
            f"[{lua(k)}] = {text(v) if isinstance(v, dict) else lua(v)}" for k, v in node.items()) + " }"
    return text(tree)


def descriptions() -> list[dict]:
    ok, out = run("hyprctl", "descriptions", "-j")
    try:
        return json.loads(out) if ok else []
    except ValueError:
        return []


def option(name: str):
    """The value Hyprland uses now."""
    ok, out = run("hyprctl", "getoption", name, "-j")
    try:
        data = json.loads(out)
    except ValueError:
        return None
    for kind in ("bool", "int", "float", "str", "css", "vec2", "gradient", "custom"):
        if kind in data:
            value = data[kind]
            if kind == "css" and len(set(str(value).split())) == 1:
                return int(str(value).split()[0])
            return value
    return None


def write_lua() -> None:
    chosen = load().get("hypr", {})
    lines = ["-- Written by the Settings app. Change things there, not here."]
    # One call per option: a value a newer Hyprland refuses costs only itself.
    lines += [f"pcall(hl.config, {table({k: v})})" for k, v in chosen.items()]
    write(LUA, "\n".join(lines) + "\n")


def set_option(name: str, value) -> tuple[bool, str]:
    """Apply at once, and keep it only if Hyprland accepted it."""
    ok, out = run("hyprctl", "eval", f"hl.config({table({name: value})})")
    if not ok or out.strip() != "ok":
        return False, out or "Hyprland did not answer"
    save("hypr", name, value)
    write_lua()
    return True, ""


def reset_option(name: str) -> tuple[bool, str]:
    save("hypr", name, None)
    write_lua()
    return run("hyprctl", "reload")
