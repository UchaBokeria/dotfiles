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
import signal
import subprocess
from pathlib import Path

STATE = Path(os.environ.get("BW_SETTINGS_DIR", Path.home() / ".local/state/blackwall"))
FILE = STATE / "settings.json"
LUA = STATE / "settings.lua"
ROOT = Path(__file__).resolve().parents[2]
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


# ---- text of the panels --------------------------------------------------
FAMILIES = ("Inter", "Inter Display", "Adwaita Sans", "Noto Sans", "Cantarell", "Roboto", "Ubuntu", "SF Pro Text", "Geist",
            "Manrope", "Figtree", "Rubik", "IBM Plex Sans", "DM Sans", "Fira Sans", "Open Sans", "JetBrainsMono Nerd Font")


def families() -> list[str]:
    """Of the fonts that read well at this size, the ones on this machine."""
    there = {part.strip() for line in run("fc-list", ":", "family")[1].splitlines() for part in line.split(",")}
    return [name for name in FAMILIES if name in there]


def set_text(key: str, value) -> tuple[bool, str]:
    save("text", key, value)
    done = run(ROOT / "theme/blackwall-theme", "--quiet", timeout=30)
    subprocess.Popen(["sh", "-c", f"'{ROOT}/eww/scripts/reload'; swaync-client -rs -sw"], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return done


# ---- colours -------------------------------------------------------------
_colours: dict = {}


def colours_now() -> dict:
    """Every colour as it is on screen now, and whether they are the owner's."""
    from blackwall_theme.palette import HANDOFF, load as palette
    from blackwall_theme.tokens import build
    stamp = tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in (FILE, HANDOFF))
    if _colours.get("stamp") != stamp:
        t = build(palette())
        names = ("red", "green", "yellow", "blue", "magenta", "cyan")
        _colours.update(stamp=stamp, now={"accent": t.accent.hex6, "background": t.bg.hex6, "text": t.fg.hex6}
                        | {name: t.palette.ansi[i].hex6 for i, name in enumerate(names, 1)})
    return _colours["now"] | {"own": bool(load().get("colours", {}).get("own"))}


def set_colour(name: str, value: str | None) -> tuple[bool, str]:
    """One own colour, which switches to own ones; None takes the wallpaper's again."""
    if value is not None and not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return False, "A colour looks like #ff8800"
    save("colours", name, value)
    return own_colours(True)


def own_colours(on: bool) -> tuple[bool, str]:
    save("colours", "own", True if on else None)
    return run(SCRIPTS / "setwall", "--colours", timeout=60)


# ---- motion and glass ----------------------------------------------------
LOOK_LUA = STATE / "look.lua"
STYLES = [("", "Default"), ("bouncy", "Bouncy"), ("jelly", "Jelly"), ("gentle", "Gentle"), ("quick", "Quick"), ("fade", "Fade")]
WINDOWS_IN = [("", "As the style"), ("popin 82%", "Grow"), ("slide", "Slide"), ("popin 98%", "Fade"), ("gnomed", "Unfold")]
WORKSPACES_IN = [("", "As the style"), ("slide", "Slide"), ("slidevert", "Slide up"), ("slidefade 18%", "Slide and fade"), ("fade", "Fade")]


#: What glass can be, 0 to 100 each: blur, bending, colour at the rim, width of the rim, light on it, dimming behind text.
GLASS = {"frosted": {"blur": 100, "bend": 35, "colour": 10, "edge": 25, "light": 45, "dim": 62},
         "clear": {"blur": 5, "bend": 40, "colour": 15, "edge": 30, "light": 60, "dim": 40},
         "lens": {"blur": 15, "bend": 95, "colour": 45, "edge": 80, "light": 75, "dim": 40},
         "prism": {"blur": 20, "bend": 85, "colour": 100, "edge": 65, "light": 95, "dim": 40}}
#: The same six for the glass tuned by hand in glass.lua, only to show where the sliders stand.
GLASS_OWN = {True: {"blur": 55, "bend": 90, "colour": 55, "edge": 37, "light": 90, "dim": 47},
             False: {"blur": 100, "bend": 72, "colour": 45, "edge": 39, "light": 78, "dim": 56}}


def glass_now(kept: dict, laptop: bool, key: str):
    """Where a slider stands: moved by hand, or as the chosen kind has it."""
    return kept.get(key, GLASS.get(kept.get("kind", ""), GLASS_OWN[laptop])[key])


def set_glass_kind(kind: str) -> tuple[bool, str]:
    """A kind sets every slider; those moved by hand before start over."""
    kept = {k: v for k, v in load().get("glass", {}).items() if k in ("move", "speed")}
    data = load()
    data["glass"] = kept | ({"kind": kind} if kind in GLASS else {})
    write(FILE, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    write_look()
    return run("hyprctl", "reload")


def write_look() -> None:
    """Read by hypr/lua/animations.lua and glass.lua, so before the rest of the settings."""
    data = load()
    glass = data.get("glass", {})
    glass = GLASS.get(glass.get("kind", ""), {}) | glass
    write(LOOK_LUA, "-- Written by the Settings app. Change things there, not here.\n"
                    f"BLACKWALL_MOTION = {lua(data.get('motion', {}))}\nBLACKWALL_GLASS = {lua(glass)}\n")


def set_look(part: str, key: str, value) -> tuple[bool, str]:
    """motion or glass; an empty value is the rice's own."""
    save(part, key, value if value not in ("", None) else None)
    write_look()
    return run("hyprctl", "reload")


# ---- Hyprland ------------------------------------------------------------
OPTION = re.compile(r"[a-z0-9_-]+([:.][a-z0-9_-]+)+")


def lua(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dict):
        return "{ " + ", ".join(f"[{lua(k)}] = {lua(v)}" for k, v in value.items()) + " }"
    if isinstance(value, (list, tuple)):
        return "{ " + ", ".join(map(lua, value)) + " }"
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
        # Hyprland lists "tap-to-click" but its Lua side only knows "tap_to_click".
        *path, leaf = re.split("[:.]", name.replace("-", "_"))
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
    data = load()
    chosen = data.get("hypr", {})
    lines = ["-- Written by the Settings app. Change things there, not here."]
    # One call per option: a value a newer Hyprland refuses costs only itself.
    lines += [f"pcall(hl.config, {table({k: v})})" for k, v in chosen.items()]
    lines += [f"pcall(hl.monitor, {monitor_lua(m)})" for m in data.get("screens", {}).values()]
    lines += [f"pcall(hl.window_rule, {rule_lua(r)})" for r in data.get("rules", {}).get("list", [])]
    if drag := data.get("drag"):
        lines.append(f"BLACKWALL_DRAG = {drag_lua(drag)}")
    if pointer := data.get("pointer", {}).get("theme"):
        size = data["pointer"].get("size", 24)
        lines += [f'hl.env("{name}", {lua(str(value))})' for name, value in (
            ("XCURSOR_THEME", pointer), ("XCURSOR_SIZE", size), ("HYPRCURSOR_SIZE", size))]
    write(LUA, "\n".join(lines) + "\n")


EMPTY = "[[EMPTY]]"
COLOUR = re.compile(r"(?:#|0x|rgba?\()?([0-9a-fA-F]{6}|[0-9a-fA-F]{8})\)?")


def colours(text: str):
    """What Hyprland shows, "d9c56b3d d984a4b1 45deg", or #ff8800, as its Lua side
    wants it. It shows alpha first; rgba() takes it last."""
    found, angle = [], 0
    for part in text.split():
        if m := re.fullmatch(r"(-?\d+)deg", part):
            angle = int(m[1])
        elif m := COLOUR.fullmatch(part):
            digits = m[1].lower()
            if len(digits) == 6:
                digits += "ff"
            elif not part.startswith(("#", "rgb")):
                digits = digits[2:] + digits[:2]
            found.append(f"rgba({digits})")
        else:
            raise ValueError(f"{part} is not a colour. Write it like #ff8800 or #ff8800cc")
    return found[0] if len(found) == 1 else {"colors": found, "angle": angle}


def meant(name: str, value):
    """A value as it was typed, as the kind of value this option takes. None: its default."""
    if not isinstance(value, str):
        return value
    text = value.strip()
    default = next((d.get("default") for d in descriptions() if plain_name(d["name"]) == plain_name(name)), None)
    if text in ("", EMPTY):
        return "" if default == "" else None
    if isinstance(default, list):
        numbers = re.findall(r"-?\d+(?:\.\d+)?", text)
        if len(numbers) != len(default):
            raise ValueError(f"This takes {len(default)} numbers")
        numbers = [float(n) if "." in n else int(n) for n in numbers]
        return None if numbers == default else numbers
    if re.fullmatch(r"-?\d+( -?\d+){3}", str(default)):
        sides = [int(n) for n in re.findall(r"-?\d+", text)]
        if len(sides) not in (1, 4):
            raise ValueError("One number, or four: top, right, bottom, left")
        return sides[0] if len(sides) == 1 else dict(zip(("top", "right", "bottom", "left"), sides))
    if re.fullmatch(r"[0-9a-f]{8}( [0-9a-f]{8})*( -?\d+deg)?", str(default)) or (str(default) == "-1" and "color" in name):
        return None if text == "-1" else colours(text)
    return value


def plain_name(name: str) -> str:
    return re.sub(r"[:.]", ":", name).replace("-", "_")


def set_option(name: str, value) -> tuple[bool, str]:
    """Apply at once, and keep it only if Hyprland accepted it."""
    try:
        value = meant(name, value)
    except ValueError as why:
        return False, str(why)
    if value is None:
        return reset_option(name)
    ok, out = run("hyprctl", "eval", f"hl.config({table({name: value})})")
    if not ok or out.strip() != "ok":
        return False, out or "Hyprland did not answer"
    save("hypr", name, value)
    write_lua()
    return True, ""


DRAG = {"where": "anywhere", "ms": 280}


def drag_lua(kept: dict) -> str:
    now = DRAG | kept
    where = now["where"] if now["where"] in ("off", "top", "anywhere") else "off"
    return f"{{ where = {lua(where)}, ms = {int(now['ms'])} }}"


def set_drag(key: str, value) -> tuple[bool, str]:
    """Moving a window by a double click (hypr/lua/doubleclick.lua)."""
    save("drag", key, value)
    write_lua()
    ok, said = run("hyprctl", "eval", f"BLACKWALL_DRAG = {drag_lua(load()['drag'])}")
    return (said == "ok", said)


def scales(width: int, height: int) -> list[str]:
    """Sizes at which a screen divides into whole points; any other is blurred."""
    return [f"{n / 120:g}" for n in range(60, 361) if width * 120 % n == 0 and height * 120 % n == 0]


def reset_option(name: str) -> tuple[bool, str]:
    save("hypr", name, None)
    write_lua()
    return run("hyprctl", "reload")


# ---- shortcuts -------------------------------------------------------------
HYPR = SCRIPTS.parent / "hypr"
KEYS_LUA = STATE / "shortcuts.lua"
MODS = ("SUPER", "CTRL", "ALT", "SHIFT")


def plain(key: str) -> str:
    """The one spelling of a shortcut; the same rule as in hypr/lua/shortcuts.lua."""
    *mods, last = [part.strip().lower() for part in key.split("+")]
    return "+".join(sorted(mods) + [last])


def shortcuts() -> list[tuple[str, str, str]]:
    """(group, shortcut, what it does) as the rice ships them."""
    out = []
    for line in (HYPR / "lua/shortcuts.tsv").read_text().splitlines():
        if line and not line.startswith("#"):
            out.append(tuple(line.split("\t")))
    return out


def current_keys() -> dict[str, str | bool]:
    return load().get("keys", {})


def key_clash(key: str, but: str = "") -> str:
    """What already answers to this shortcut, or nothing."""
    want, moved = plain(key), current_keys()
    for _group, old, name in shortcuts():
        now = moved.get(plain(old), old)
        if plain(old) != but and now and plain(now) == want:
            return name
    for one in load().get("own", {}).get("list", []):
        if plain(one["key"]) == want and one["key"] != but:
            return one["name"]
    m = re.fullmatch(r"(shift\+)?super\+(\d|f\d{1,2})", want)
    return ("a workspace" if m else "")


def write_keys() -> tuple[bool, str]:
    data = load()
    moved = ", ".join(f"[{lua(k)}] = {lua(v)}" for k, v in data.get("keys", {}).items())
    own = ", ".join("{ key = %s, run = %s, name = %s }" % (lua(o["key"]), lua(o["run"]), lua(o["name"]))
                    for o in data.get("own", {}).get("list", []))
    write(KEYS_LUA, "-- Written by the Settings app. Change things there, not here.\n"
                    f"return {{ moved = {{ {moved} }}, own = {{ {own} }} }}\n")
    return run("hyprctl", "reload")


def move_key(old: str, new) -> tuple[bool, str]:
    """new: a shortcut, False for off, None for the rice's own."""
    if new and (taken := key_clash(new, plain(old))):
        return False, f"{new} already does: {taken}"
    save("keys", plain(old), None if new and plain(new) == plain(old) else new)
    return write_keys()


def own_keys(entries: list[dict]) -> tuple[bool, str]:
    save("own", "list", entries)
    return write_keys()


# ---- idle times ------------------------------------------------------------
IDLE = STATE / "hypridle.conf"
#: setting -> (hypridle step, minutes or seconds after it), first one is the setting itself
IDLE_STEPS = {
    "keys_off": [("keyboard-off", 0)],
    "dim": [("dim", 0)],
    "lock_battery": [("lock-battery", 0), ("off-battery", 30)],
    "lock_charger": [("lock-charger", 0), ("off-charger", 30)],
    "sleep": [("sleep", 1)],
    "sleep_charger": [("sleep-charger", 0)],
}
NEVER = 31536000            # hypridle has no "never"; a year does


def idle_times() -> dict[str, int]:
    text = (HYPR / "hypridle.conf").read_text()
    out = {}
    for name, steps in IDLE_STEPS.items():
        m = re.search(r"timeout = (\d+)[^}]*?on-timeout = [^\n]*idle " + steps[0][0] + r"\n", text)
        out[name] = int(m[1]) - steps[0][1] if m and int(m[1]) < NEVER else 0
    return out | load().get("idle", {})


def set_idle(name: str, seconds: int) -> tuple[bool, str]:
    save("idle", name, int(seconds))
    times = idle_times()
    if times["dim"] and times["dim"] >= times["lock_battery"]:
        note = "The screen now locks before it dims"
    else:
        note = ""
    text = (HYPR / "hypridle.conf").read_text()
    for key, steps in IDLE_STEPS.items():
        for step, after in steps:
            text = re.sub(r"timeout = \d+([^}]*?on-timeout = [^\n]*idle " + step + r"\n)",
                          lambda m, s=times[key] + after if times[key] else NEVER: f"timeout = {s}{m[1]}", text)
    write(IDLE, text)
    run("pkill", "-x", "hypridle")
    subprocess.Popen(["hypridle", "-c", str(IDLE)], start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return (False, note) if note else (True, "")


def set_event(name: str, what: str | None) -> tuple[bool, str]:
    """What a lid, a button or an empty battery does. blackwall-power reads it, and
    holds back the system's own answer where the owner chose another."""
    save("events", name, what)
    pid = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "blackwall/power-watch.pid"
    try:
        os.kill(int(pid.read_text()), signal.SIGUSR1)
    except (OSError, ValueError):
        subprocess.Popen([str(SCRIPTS / "blackwall-power"), "watch"], start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True, ""


# ---- screens ---------------------------------------------------------------
TURNS = [(0, "Normal"), (1, "Right"), (2, "Upside down"), (3, "Left")]


def screens() -> list[dict]:
    """Connected screens. The laptop's own belongs to blackwall-power."""
    ok, out = run("hyprctl", "monitors", "all", "-j")
    try:
        found = json.loads(out) if ok else []
    except ValueError:
        found = []
    return [m for m in found if not m["name"].startswith(("eDP", "LVDS", "HEADLESS"))]


def monitor_lua(m: dict) -> str:
    if m.get("off"):
        return "{ output = %s, disabled = true }" % lua(m["output"])
    return "{ output = %s, mode = %s, position = %s, scale = %s, transform = %d }" % (
        lua(m["output"]), lua(m.get("mode", "preferred")), lua(m.get("position", "auto")),
        lua(str(m.get("scale", "auto"))), int(m.get("transform", 0)))


def try_screen(now: dict, **change) -> tuple[bool, str]:
    """Show it without keeping it; keep_screen() or a reload decides."""
    want = {"output": now["name"], "mode": f"{now['width']}x{now['height']}@{now['refreshRate']:.2f}",
            "position": f"{now['x']}x{now['y']}", "scale": now["scale"], "transform": now.get("transform", 0)}
    want |= load().get("screens", {}).get(now["name"], {}) | change
    if want.get("off") and sum(not m.get("disabled") for m in json.loads(run("hyprctl", "monitors", "-j")[1] or "[]")) < 2:
        return False, "This is the only screen that is on"
    ok, out = run("hyprctl", "eval", f"hl.monitor({monitor_lua(want)})")
    if not ok or out.strip() != "ok":
        return False, out
    TRIED[now["name"]] = want
    return True, ""


TRIED: dict[str, dict] = {}


def keep_screen() -> tuple[bool, str]:
    for name, want in TRIED.items():
        save("screens", name, want)
    TRIED.clear()
    write_lua()
    return True, ""


def drop_screen() -> tuple[bool, str]:
    TRIED.clear()
    return run("hyprctl", "reload")


# ---- rules for one program's windows ---------------------------------------
RULES = {"float": ("Always floats", {"float": True}), "tile": ("Always in the row", {"tile": True}),
         "pin": ("Stays above, on every workspace", {"float": True, "pin": True}),
         "full": ("Opens full screen", {"fullscreen": True}), "max": ("Opens maximized", {"maximize": True}),
         "glass": ("On glass", {"tag": "+hyprglass_enabled", "opacity": "0.86 0.80"}),
         "solid": ("Never see-through", {"opaque": True, "no_blur": True}),
         "awake": ("Keeps the screen on while full screen", {"idle_inhibit": "fullscreen"})}


def rule_lua(rule: dict) -> str:
    what = rule["what"]
    effect = {"workspace": what.split(":", 1)[1]} if what.startswith("ws:") else RULES[what][1]
    inside = ", ".join(f"{k} = {lua(v)}" for k, v in effect.items())
    return "{ match = { class = %s }, %s }" % (lua("^(" + re.escape(rule["class"]) + ")$"), inside)


def rule_text(what: str) -> str:
    return f"Opens on workspace {what[3:]}" if what.startswith("ws:") else RULES[what][0]


def set_rules(rules: list[dict]) -> tuple[bool, str]:
    before = load().get("rules", {}).get("list", [])
    for rule in rules:
        if rule not in before:
            ok, out = run("hyprctl", "eval", f"hl.window_rule({rule_lua(rule)})")
            if out.strip() != "ok":
                return False, out
    save("rules", "list", rules)
    write_lua()
    return run("hyprctl", "reload")


def classes() -> list[str]:
    ok, out = run("hyprctl", "clients", "-j")
    try:
        return sorted({c["class"] for c in json.loads(out) if c.get("class")}, key=str.lower) if ok else []
    except ValueError:
        return []


SHARE_ALL = STATE / "share-everything"


def hide_private(on: bool) -> tuple[bool, str]:
    if on:
        SHARE_ALL.unlink(missing_ok=True)
    else:
        write(SHARE_ALL, "")
    return run("hyprctl", "reload")


# ---- apps at login, pointer --------------------------------------------------
START = STATE / "start-apps"


def set_start(apps: list[dict]) -> tuple[bool, str]:
    save("start", "list", apps)
    write(START, "".join(json.dumps({k: a[k] for k in ("id", "names", "ws", "how") if a.get(k)}) + "\n" for a in apps))
    return True, ""


def pointers() -> list[str]:
    found = set()
    for base in (Path.home() / ".icons", Path.home() / ".local/share/icons", Path("/usr/share/icons")):
        found |= {p.parent.name for p in base.glob("*/cursors")} | {p.parent.name for p in base.glob("*/manifest.hl")}
    return sorted(found, key=str.lower)


def set_pointer(theme: str | None = None, size: int | None = None) -> tuple[bool, str]:
    now = load().get("pointer", {})
    theme, size = theme or now.get("theme") or gsetting("cursor-theme") or "Adwaita", int(size or now.get("size", 24))
    ok, out = run("hyprctl", "setcursor", theme, size)
    if not ok:
        return False, out
    run("gsettings", "set", "org.gnome.desktop.interface", "cursor-theme", theme)
    run("gsettings", "set", "org.gnome.desktop.interface", "cursor-size", size)
    save("pointer", "theme", theme)
    save("pointer", "size", size)
    write_lua()
    return True, ""


def gsetting(name: str) -> str:
    return run("gsettings", "get", "org.gnome.desktop.interface", name)[1].strip("'")


# ---- dictation (Voxtype) ---------------------------------------------------
VOICE_CONF = Path.home() / ".config/voxtype/config.toml"
VOICE_MARK = "# Written by the Settings app. Change things there, not here.\n"
VOICE = {"engine": "parakeet", "language": "auto", "model": "base", "endpoint": "http://127.0.0.1:8765",
         "output": "paste", "hold": False, "punctuation": False, "sounds": True, "pause": True}
#: What makes it another setup; the rest are habits that go along.
VOICE_KIND = ("engine", "language", "model", "endpoint")
VOICE_LANGUAGES = [("auto", "Any"), ("en", "English"), ("ru", "Russian"), ("ka", "Georgian"), ("en,ru", "English and Russian"),
                   ("en,ru,ka", "All three")]


def voice() -> dict:
    kept = load().get("voice", {}).get("now", {})
    return VOICE | {k: v for k, v in kept.items() if k in VOICE}


def voice_kind(v: dict) -> tuple:
    """Only the parts its engine reads."""
    parts = {"parakeet": (), "whisper": ("language", "model"), "server": ("language", "model", "endpoint")}[v["engine"]]
    return (v["engine"], *(v[p] for p in parts))


def voice_name(v: dict) -> str:
    said = dict(VOICE_LANGUAGES).get(v["language"], v["language"])
    return {"parakeet": "Parakeet", "whisper": f"Whisper {v['model']}, {said}",
            "server": f"{v['model']} at {v['endpoint'].split('://')[-1]}, {said}"}[v["engine"]]


def voice_toml(v: dict) -> str:
    text = json.dumps                               # a TOML string is written the same way
    flag = lambda b: "true" if b else "false"       # noqa: E731
    lines = [VOICE_MARK, 'state_file = "auto"', f'engine = {text("parakeet" if v["engine"] == "parakeet" else "whisper")}',
             "", "[hotkey]", "enabled = false", "", "[audio]", 'device = "default"', "sample_rate = 16000",
             "max_duration_secs = 120", f"pause_media = {flag(v['pause'])}", "", "[audio.feedback]", f"enabled = {flag(v['sounds'])}", ""]
    if v["engine"] == "parakeet":
        lines += ["[parakeet]", 'model = "parakeet-tdt-0.6b-v3"', "on_demand_loading = true"]
    else:
        languages = v["language"].split(",")
        lines += ["[whisper]"]
        if v["engine"] == "server":
            # A server takes one language; Voxtype would use the first of a list.
            lines += ['backend = "remote"', f"remote_endpoint = {text(v['endpoint'])}", f"remote_model = {text(v['model'])}",
                      f"language = {text(languages[0])}"]
        else:
            lines += [f"model = {text(v['model'])}", "on_demand_loading = true",
                      f"language = {text(languages if len(languages) > 1 else languages[0])}"]
    lines += ["", "[output]", f"mode = {text(v['output'])}", "fallback_to_clipboard = true", "",
              "[output.notification]", "on_transcription = false", "", "[text]", f"spoken_punctuation = {flag(v['punctuation'])}", ""]
    return "\n".join(lines)


def set_voice(**change) -> tuple[bool, str]:
    old = voice()
    new = old | change
    if new["engine"] == "server" and not re.fullmatch(r"https?://[^\s/]+(/\S*)?", new["endpoint"]):
        return False, "The address starts with http:// or https://"
    data = load().get("voice", {})
    if voice_kind(new) != voice_kind(old):
        recent = [r for r in data.get("recent", []) if voice_kind(VOICE | r) not in (voice_kind(old), voice_kind(new))]
        save("voice", "recent", ([old] + recent)[:8])
    save("voice", "now", new)
    if VOICE_CONF.exists() and not VOICE_CONF.read_text().startswith(VOICE_MARK):
        VOICE_CONF.replace(VOICE_CONF.with_name("config.toml.mine"))
    write(VOICE_CONF, voice_toml(new))
    if run("systemctl", "--user", "is-active", "-q", "voxtype")[0]:
        return run("systemctl", "--user", "restart", "voxtype")
    return True, ""


def forget_voice(one: dict) -> tuple[bool, str]:
    save("voice", "recent", [r for r in load().get("voice", {}).get("recent", []) if r != one])
    return True, ""


# ---- warm colours in the evening ---------------------------------------------
NIGHT = {"auto": False, "from": "21:00", "to": "07:00", "warmth": 4300}
UNITS = Path.home() / ".config/systemd/user"


def night() -> dict:
    return NIGHT | load().get("night", {})


def set_night(**change) -> tuple[bool, str]:
    for name in ("from", "to"):
        if name in change:
            found = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(change[name]).strip())
            if not found:
                return False, "A time looks like 21:30"
            change[name] = f"{int(found[1]):02d}:{found[2]}"
    now = night() | change
    if now["from"] == now["to"]:
        return False, "The two times are the same"
    save("night", next(iter(change)), next(iter(change.values())))
    timer = UNITS / "blackwall-night.timer"
    if not now["auto"]:
        done = run("systemctl", "--user", "disable", "--now", "blackwall-night.timer") if timer.exists() else (True, "")
    else:
        # The service ends at once while the filter it started stays.
        write(UNITS / "blackwall-night.service", "[Unit]\nDescription=Warm colours by the clock\n\n[Service]\nType=oneshot\n"
              f"KillMode=process\nExecStart={SCRIPTS / 'blackwall-night'} auto\n")
        write(timer, "[Unit]\nDescription=Warm colours by the clock\nPartOf=graphical-session.target\n\n[Timer]\n"
              f"OnActiveSec=5\nOnCalendar={now['from']}\nOnCalendar={now['to']}\nAccuracySec=5s\n\n"
              "[Install]\nWantedBy=graphical-session.target\n")
        run("systemctl", "--user", "daemon-reload")
        run("systemctl", "--user", "enable", "blackwall-night.timer")
        done = run("systemctl", "--user", "restart", "blackwall-night.timer")
    if "warmth" in change and run("pgrep", "-x", "hyprsunset")[0]:
        return script("night", "on")            # glides from what it is now
    return done


# ---- notifications during full screen ------------------------------------------
QUIET_FULL = STATE / "quiet-fullscreen"


def forget_shares() -> tuple[bool, str]:
    """Every remembered answer to "Select what to share"."""
    from gi.repository import Gio, GLib
    place = ("org.freedesktop.impl.portal.PermissionStore", "/org/freedesktop/impl/portal/PermissionStore", "org.freedesktop.impl.portal.PermissionStore")
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        for one in bus.call_sync(*place, "List", GLib.Variant("(s)", ("screencast",)), None, 0, 5000, None).unpack()[0]:
            bus.call_sync(*place, "Delete", GLib.Variant("(ss)", ("screencast", one)), None, 0, 5000, None)
    except GLib.Error as problem:
        # Nothing was ever remembered: the table does not exist yet.
        return ("NotFound" in problem.message, problem.message)
    return True, ""


def quiet_fullscreen(on: bool) -> tuple[bool, str]:
    if on:
        write(QUIET_FULL, "")
    else:
        QUIET_FULL.unlink(missing_ok=True)
    return run("hyprctl", "reload")
