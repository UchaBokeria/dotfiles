"""Every key combination there is, and what each one does. No window here."""
from __future__ import annotations

from . import store

TABS = [("set", "Set"), ("own", "Mine"), ("SUPER", "Super"), ("SUPER + SHIFT", "+ Shift"), ("SUPER + CTRL", "+ Ctrl"),
        ("SUPER + ALT", "+ Alt"), ("CTRL + ALT", "Ctrl Alt"), ("special", "Special")]
MODS = [key for key, _title in TABS if key.startswith(("SUPER", "CTRL"))]
KEYS = [*"ABCDEFGHIJKLMNOPQRSTUVWXYZ", *"1234567890", *(f"F{n}" for n in range(1, 13)), "Left", "Right", "Up", "Down",
        "Return", "Space", "Tab", "Escape", "BackSpace", "Delete", "Insert", "Home", "End", "Prior", "Next", "Print", "Pause",
        "grave", "minus", "equal", "bracketleft", "bracketright", "backslash", "semicolon", "apostrophe", "comma", "period", "slash"]
#: Keys with a name of their own, that need no other key.
SPECIAL = ["XF86AudioRaiseVolume", "XF86AudioLowerVolume", "XF86AudioMute", "XF86AudioMicMute", "XF86AudioPlay", "XF86AudioPause", "XF86AudioNext",
           "XF86AudioPrev", "XF86AudioStop", "XF86MonBrightnessUp", "XF86MonBrightnessDown", "XF86KbdBrightnessUp", "XF86KbdBrightnessDown",
           "XF86KbdLightOnOff", "XF86TouchpadToggle", "XF86Display", "XF86SelectiveScreenshot", "XF86PowerOff", "XF86Sleep", "XF86RFKill",
           "XF86Launch1", "XF86Launch3", "XF86Launch4", "XF86Calculator", "XF86Mail", "XF86HomePage", "XF86Search", "XF86Explorer", "XF86Tools",
           *(f"F{n}" for n in range(1, 13)), "Print", "Pause", "Insert"]
SAY = {"XF86AudioRaiseVolume": "Volume up", "XF86AudioLowerVolume": "Volume down", "XF86AudioMute": "Mute", "XF86AudioMicMute": "Microphone",
       "XF86AudioPlay": "Play", "XF86AudioPause": "Pause", "XF86AudioNext": "Next", "XF86AudioPrev": "Previous", "XF86AudioStop": "Stop",
       "XF86MonBrightnessUp": "Brighter", "XF86MonBrightnessDown": "Darker", "XF86KbdBrightnessUp": "Keyboard light up (Fn F3)",
       "XF86KbdBrightnessDown": "Keyboard light down (Fn F2)", "XF86KbdLightOnOff": "Keyboard light", "XF86TouchpadToggle": "Touchpad (Fn F10)",
       "XF86Display": "Screens (Fn F9)", "XF86SelectiveScreenshot": "Picture (Fn F6)", "XF86PowerOff": "Power button", "XF86Sleep": "Sleep (Fn F11)",
       "XF86RFKill": "Flight mode (Fn F12)", "XF86Launch1": "ROG key", "XF86Launch3": "Fn F4", "XF86Launch4": "Fn F5"}
#: Done by the system itself, whatever is set here.
SYSTEM = {"xf86sleep": "Sleep", "xf86rfkill": "All radios off and on"}
SIGNS = {"grave": "`", "minus": "-", "equal": "=", "bracketleft": "[", "bracketright": "]", "backslash": "\\", "semicolon": ";", "apostrophe": "'",
         "comma": ",", "period": ".", "slash": "/", "return": "Enter", "prior": "Page Up", "next": "Page Down", "backspace": "Backspace",
         "mouse:272": "left button", "mouse:273": "right button", "mouse_down": "wheel down", "mouse_up": "wheel up"}


def held() -> dict[str, str]:
    """Combinations that count: one rule for ten workspaces, so not in the list of names."""
    out = {f"super+{n % 10}": f"Go to workspace {n}" for n in range(1, 11)}
    out |= {f"shift+super+{n % 10}": f"Window to workspace {n}" for n in range(1, 11)}
    out |= {f"super+f{n}": f"Hidden workspace {n}" for n in range(1, 13)}
    out |= {f"shift+super+f{n}": f"Window to hidden workspace {n}" for n in range(1, 13)}
    return out


def taken() -> dict[str, dict]:
    """What answers now, by the plain spelling of its keys."""
    out = {key: {"name": name, "kind": "fixed", "group": "Workspaces"} for key, name in (held() | SYSTEM).items()}
    for key in SYSTEM:
        out[key]["group"] = "Special keys"
    moved = store.current_keys()
    for group, old, name in store.shortcuts():
        now = moved.get(store.plain(old), old)
        entry = {"name": name, "kind": "rice", "old": old, "group": group, "moved": now != old}
        if now:
            out[store.plain(now)] = entry | {"key": now}
        else:
            out[f"off:{store.plain(old)}"] = entry | {"key": ""}
    for one in store.load().get("own", {}).get("list", []):
        out[store.plain(one["key"])] = {"name": one["name"], "kind": "own", "run": one["run"], "group": "My own", "key": one["key"]}
    return out


def told(key: str) -> str:
    """The way it stands on a keyboard."""
    *mods, last = [part.strip() for part in key.split("+")]
    mods.sort(key=lambda m: ("super", "ctrl", "alt", "shift").index(m.lower()) if m.lower() in ("super", "ctrl", "alt", "shift") else 9)
    last = SAY.get(last) or SIGNS.get(last.lower()) or (last.upper() if len(last) == 1 else last[:1].upper() + last[1:])
    return " + ".join([*(m.capitalize() for m in mods), last])


def combos(tab: str | None) -> list[tuple[str, list[dict]]]:
    """(heading, entries) of one tab, set ones first; None is all of them at once."""
    now = taken()

    def entry(key: str) -> dict:
        found = now.get(store.plain(key))
        return {"kind": "free", "name": "", "group": ""} | (found or {}) | {"key": key, "shown": told(key)}

    def ready(plain: str, e: dict) -> dict:
        key = e.get("key", plain) if e["kind"] != "fixed" else plain
        return e | {"key": key, "shown": told(key) if key else ""}
    groups: dict[str, list[dict]] = {}
    if tab in ("set", "own", None):
        for plain, e in now.items():
            if tab != "own" or e["kind"] == "own":
                groups.setdefault(e["group"], []).append(ready(plain, e))
    if tab in ("set", "own"):
        return sorted(groups.items(), key=lambda g: 0 if g[0] == "My own" else 2 if g[0] in ("Workspaces", "Special keys", "Laptop keys") else 1)
    if tab == "special":
        every = [entry(key) for key in SPECIAL]
        return [("Set", [e for e in every if e["name"]]), ("Empty", [e for e in every if not e["name"]])]
    if tab:
        every = [entry(f"{tab} + {key}") for key in KEYS]
        known = {store.plain(e["key"]) for e in every}
        wanted = sorted(m.strip().lower() for m in tab.split("+"))
        more = [ready(plain, e) for plain, e in now.items()         # the mouse, and keys only this keyboard has
                if not plain.startswith("off:") and plain not in known and plain.split("+")[:-1] == wanted]
        return [("Set", [e for e in every if e["name"]] + more), ("Empty", [e for e in every if not e["name"]])]
    free = [entry(f"{mods} + {key}") for mods in MODS for key in KEYS] + [entry(key) for key in SPECIAL]
    return [*groups.items(), ("Empty", [e for e in free if not e["name"]])]
