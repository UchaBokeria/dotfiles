"""What the Settings app shows: pages, cards and rows, as plain data.

A row says what it is called, which control it wants, and how to read and
change the value. `opt` names a Hyprland option, which needs neither.
"""
from __future__ import annotations

import json
import shutil
import struct
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import store


@dataclass
class Row:
    kind: str                       # switch slider choice list text colour button info keys newkey newrule newstart chart items tiles
    title: str
    hint: str = ""
    opt: str = ""
    get: Callable[[dict], Any] | None = None
    set: Callable[[Any], Any] | None = None
    options: Any = ()               # [(value, label)] or a function giving them
    lo: float = 0
    hi: float = 100
    step: float = 1
    unit: str = ""
    words: str = ""                 # extra search words
    trial: bool = False             # shown first, kept only when confirmed
    leave: bool = False             # a button after which the window is in the way
    picture: str = ""               # an icon name, or a file, shown in front of it


@dataclass
class Page:
    key: str
    icon: str
    title: str
    groups: list[tuple[str, list[Row]]] = field(default_factory=list)
    more: Callable[[dict], list] | None = None      # groups that depend on what is connected
    whole: Callable[[Any], Any] | None = None       # a page that draws itself: gets the window, gives a widget


NEW_TAB = ("/etc/opt/chrome/policies/managed/blackwall-newtab.json", "/etc/brave/policies/managed/blackwall-newtab.json")
#: The coloured picture of a page, blackwall-NAME; `icon` is the plain sign for those who switch pictures off.
PICTURES = {"look": "look", "display": "display", "windows": "window", "input": "mouse", "keys": "keyboard", "perf": "speed", "power": "battery",
            "net": "wifi", "sound": "sound", "voice": "microphone", "notify": "bell", "apps": "apps", "clock": "clock", "start": "login", "sensors": "heat", "all": "services"}


def pictures() -> bool:
    return bool(store.load().get("ui", {}).get("pictures", True))


def spawn(*cmd):
    subprocess.Popen([str(c) for c in cmd], start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True, ""


def look(part: str, key: str, usual) -> dict:
    """Reads and writes one choice about motion or glass."""
    return {"get": lambda f: f["kept"].get(part, {}).get(key, usual), "set": lambda v: store.set_look(part, key, None if v == usual else v)}


def colour(title: str, name: str, hint: str = "") -> Row:
    return Row("colour", title, hint, get=lambda f: store.colours_now()[name], set=lambda v: store.set_colour(name, v), options=name, words="color theme own custom")


def answer(name: str, *args) -> dict:
    ok, out = store.script(name, *args)
    try:
        data = json.loads(out) if ok else {}
        return data if isinstance(data, dict) else {"list": data}
    except ValueError:
        return {}


def _log(name: str, fields: int) -> list[list[float]]:
    out = []
    try:
        for line in (store.STATE / name).read_text().splitlines():
            part = line.split(",")
            if len(part) == fields:
                out.append(part)
    except OSError:
        pass
    return out


COMMON = {
    "power": lambda: answer("power", "status"),
    "audio": lambda: answer("audio", "status"),
    "sinks": lambda: answer("audio", "sinks").get("list", []),
    "sources": lambda: answer("audio", "sources").get("list", []),
    "share": lambda: answer("share", "status"),
    "reopen": lambda: answer("reopen", "status"),
    "dnd": lambda: store.script("quiet", "dnd-state")[1] == "true",
    "night": lambda: store.run("pgrep", "-x", "hyprsunset")[0],
    "hypr": lambda: {d["name"]: d for d in store.descriptions()},
    "kept": store.load,
    "idle": store.idle_times,
    "screens": store.screens,
}
#: Slower questions, asked only for the page that shows the answer.
ONLY = {
    "net": {
        "net": lambda: answer("net", "status"),
        "wifi": lambda: answer("net", "wifi-list").get("list", []),
        "bt": lambda: answer("net", "bt-list").get("list", []),
        "vpn": lambda: answer("vpn", "status"),
    },
    "power": {
        "users": lambda: answer("power", "users").get("list", []),
        "modes": lambda: answer("power", "modes"),
        "battery_log": lambda: _log("battery.csv", 4),
        "sleep_log": lambda: _log("sleep.csv", 4),
    },
    "display": {"brightness": lambda: store.script("power", "brightness")[1]},
    "perf": {"perf": lambda: answer("perf", "status")},
    "clock": {"zones": lambda: json.loads(store.run(store.SCRIPTS / "blackwall-cal", "zones")[1] or "[]"),
              "zone": lambda: store.run("timedatectl", "show", "-p", "Timezone", "--value")[1].strip()},
    "sound": {"apps": lambda: answer("audio", "apps").get("list", [])},
    "notify": {"silenced": lambda: answer("quiet", "silenced").get("list", []), "programs": lambda: answer("quiet", "programs").get("list", [])},
    "apps": {"opens": lambda: __import__("blackwall_settings.defaults", fromlist=["facts"]).facts()},
}


def facts(asks: dict) -> dict:
    """What the pages read, asked at the same time so a page opens quickly."""
    if not asks:
        return {}
    with ThreadPoolExecutor(len(asks)) as pool:
        jobs = {name: pool.submit(ask) for name, ask in asks.items()}
    out = {}
    for name, job in jobs.items():
        try:
            out[name] = job.result()
        except Exception:                           # noqa: BLE001 - one missing answer is one empty row
            out[name] = {}
    if "kept" in out:
        out["chosen"] = out["kept"].get("hypr", {}) if out["kept"] else {}
    return out


def power(*path):
    def read(f):
        node = f["power"]
        for step in path:
            node = node.get(step) if isinstance(node, dict) else None
        return node
    return read


def tell(name, *args):
    return lambda value: store.script(name, *args, str(value))


def toggle(name, *args):
    """For a script that can only turn something over. The window asks for the
    state of this moment first, so a switch drawn from an older one is right too."""
    work = lambda _value: store.script(name, *args)
    work.turns = True
    return work


def devices(key):
    return lambda f: [(d.get("name"), d.get("desc") or d.get("description") or d.get("name")) for d in f[key]]


def default_device(key):
    return lambda f: next((d.get("name") for d in f[key] if d.get("default") or d.get("active")), None)


def volume(which: str):
    return lambda value: store.run("wpctl", "set-volume", "-l", "1", f"@DEFAULT_AUDIO_{which}@", f"{int(value)}%")


def minutes(name: str):
    return {"get": lambda f: round(f["idle"].get(name, 0) / 60, 1),
            "set": lambda value: store.set_idle(name, int(value * 60)), "unit": " min"}


def kept(section: str, key: str, default):
    return {"get": lambda f: f["kept"].get(section, {}).get(key, default),
            "set": lambda value: (store.save(section, key, value), (True, ""))[1]}


def wifi(f):
    for one in f["wifi"][:12]:
        about = [f"{one.get('signal')}% signal", one.get("band", ""), "open" if not one.get("secure") else one.get("sec", "")]
        name = one["ssid"]
        buttons = [] if one.get("active") else [("Connect", lambda n=name: spawn(store.SCRIPTS / "blackwall-net", "wifi-connect", n))]
        if one.get("saved") and not one.get("active"):
            buttons.append(("Forget", lambda n=name: store.script("net", "wifi-forget", n)))
        yield name, ("Connected, " if one.get("active") else "") + ", ".join(a for a in about if a), buttons


def bluetooth(f):
    for one in f["bt"][:12]:
        mac = one["mac"]
        about = "Connected" if one.get("connected") else "Paired" if one.get("paired") else "Nearby"
        if one.get("battery"):
            about += f", battery {one['battery']}"
        buttons = [("Disconnect", lambda m=mac: store.script("net", "bt-disconnect", m))] if one.get("connected") else [
            ("Connect", lambda m=mac: store.script("net", "bt-connect", m, timeout=25))]
        yield one.get("name") or mac, about, buttons


def tunnels(f):
    """The other ways in besides Tailscale; one that is not set up yet opens its form."""
    vpn, form = store.SCRIPTS / "blackwall-vpn", store.SCRIPTS / "blackwall-vpn-form"
    for one in f.get("vpn", {}).get("wg", {}).get("tunnels", []):
        name = one["name"]
        about = f"WireGuard, {one['address']}, {one['online']} of {len(one['peers'])} machines online" if one["up"] else "WireGuard, off"
        yield name, about, [("Turn off" if one["up"] else "Turn on", lambda n=name: spawn(vpn, "wg-toggle", n)),
                            ("Change", lambda n=name: spawn(form, "wg", n))]
    forti = f.get("vpn", {}).get("forti", {})
    if forti.get("present"):
        ready = forti.get("configured") or forti.get("up")
        yield "Fortinet", "Connected" if forti.get("up") else forti.get("host") or "Not set up yet", (
            [("Turn off" if forti.get("up") else "Turn on", lambda: spawn(vpn, "forti-toggle"))] if ready else []) + [
            ("Change" if ready else "Set up", lambda: spawn(form, "forti"))]


def net_groups(f):
    """What the VPN panel can do as well: accounts, a way out, the other tunnels."""
    ts, script = f.get("vpn", {}).get("ts", {}), store.SCRIPTS / "blackwall-vpn"
    groups = []
    if ts.get("present"):
        def accounts(_f):
            for one in ts.get("profiles", []):
                yield one["label"], "In use" if one["active"] else one["sub"], [] if one["active"] else [
                    ("Use", lambda i=one["id"]: store.script("vpn", "ts-switch", i, timeout=30))]
        exits = ts.get("exits", [])
        groups.append(("Tailscale accounts", [
            Row("items", "", options=accounts),
            Row("button", "Another account", "The browser opens; the account in use stays until you are through",
                options="Sign in", set=lambda _: spawn(script, "ts-add"), words="tailscale add login"),
        ]))
        if exits:
            groups.append(("Way out to the internet", [
                Row("list", "Through", "Another machine of yours stands in for this one", words="exit node tailscale",
                    get=lambda _f: next((e["ip"] for e in exits if e["active"]), "none"),
                    set=lambda ip: store.script("vpn", "ts-exit", ip, timeout=20),
                    options=[("none", "This machine itself")] + [(e["ip"], e["name"] + ("" if e["online"] else ", offline")) for e in exits]),
            ]))
    found = list(tunnels(f))
    if found:
        groups.append(("Other tunnels", [Row("items", "", options=lambda _f: found, words="wireguard fortinet vpn")]))
    return groups


def cities(f):
    for one in f["zones"]:
        yield one["label"], f"{one['time']}. {one['about']}", [("Remove", lambda z=one["tz"]: spawn(store.SCRIPTS / "blackwall-clocks", "remove", z))]


def busiest(f):
    for one in f["users"][:6]:
        yield one["name"], "", f"{one['cpu']:.0f}%"


def sleeps(f):
    for when, hours, before, after in reversed(f["sleep_log"][-6:]):
        lost = int(before) - int(after)
        rate = f", {lost / float(hours):.1f}% an hour" if float(hours) >= 0.5 and lost > 0 else ""
        yield (time.strftime("%a %d %b, %H:%M", time.localtime(int(when))),
               f"{float(hours):.1f} hours asleep{rate}", f"{before}% to {after}%")


def own_shortcuts(f):
    mine = f["kept"].get("own", {}).get("list", [])
    for one in mine:
        yield one["name"], f"{one['key']}   {one['run']}", [
            ("Remove", lambda o=one: store.own_keys([x for x in store.load()["own"]["list"] if x != o]))]


def rules_now(f):
    for one in f["kept"].get("rules", {}).get("list", []):
        yield one["class"], store.rule_text(one["what"]), [
            ("Remove", lambda o=one: store.set_rules([r for r in store.load()["rules"]["list"] if r != o]))]


def start_words(one: dict) -> str:
    how = {"float": "floating", "row": "in the row", "full": "full screen", "max": "maximized"}.get(one.get("how", ""), "")
    return ", ".join(p for p in (f"Workspace {one['ws']}" if one.get("ws") else "", how) if p).capitalize()


def start_now(f):
    for one in f["kept"].get("start", {}).get("list", []):
        yield one["name"], start_words(one), [
            ("Change", ("app", one["id"], one["name"])),
            ("Remove", lambda o=one: store.set_start([a for a in store.load()["start"]["list"] if a != o]))]


def sized(scale: str) -> str:
    return f"{float(scale) * 100:.0f}%"


def screen_groups(f) -> list[tuple[str, list["Row"]]]:
    """One card per connected screen, drawn when the page opens."""
    out = []
    for m in f.get("screens") or []:
        modes = [(x, x.replace("x", " × ", 1).replace("@", ", ").replace("Hz", " Hz")) for x in m.get("availableModes", [])]
        now = f"{m['width']}x{m['height']}@{m['refreshRate']:.2f}Hz"
        others = [o for o in f["screens"] if o["name"] != m["name"]]
        places = [("auto", "Automatic")] + [p for o in others for p in (
            (f"{o['x'] + int(o['width'] / o['scale'])}x{o['y']}", f"Right of {o['name']}"),
            (f"{o['x'] - int(m['width'] / m['scale'])}x{o['y']}", f"Left of {o['name']}"),
            (f"{o['x']}x{o['y'] - int(m['height'] / m['scale'])}", f"Above {o['name']}"))]
        rows = [
            Row("list", "Resolution", get=lambda _f, n=now: n, options=modes, trial=True,
                set=lambda v, m=m: store.try_screen(m, mode=v.removesuffix("Hz"))),
            Row("list", "Size of everything", "Only sizes that stay sharp on this screen", get=lambda _f, m=m: f"{m['scale']:g}", trial=True,
                options=[(s, sized(s)) for s in store.scales(m["width"], m["height"])],
                set=lambda v, m=m: store.try_screen(m, scale=float(v))),
            Row("list", "Turned", get=lambda _f, m=m: m.get("transform", 0), options=store.TURNS, trial=True,
                set=lambda v, m=m: store.try_screen(m, transform=v)),
        ]
        if len(places) > 1:
            rows.append(Row("list", "Place", get=lambda _f, m=m: f"{m['x']}x{m['y']}", options=places, trial=True,
                            set=lambda v, m=m: store.try_screen(m, position=v)))
            rows.append(Row("switch", "On", get=lambda _f, m=m: not m.get("disabled"), trial=True,
                            set=lambda on, m=m: store.try_screen(m, off=not on)))
        name = " ".join(w for w in m.get("description", "").replace("Invalid Vendor Codename - ", "").split()[:4])
        out.append((f"{m['name']}  {name}", rows))
    return out


def hertz(f) -> list:
    return [(hz, f"{hz} Hz") for hz in f["power"]["rates"]]


def hertz_on(key: str, value):
    store.save("power", key, int(value))
    return store.script("power", "refresh", "again")


def app_volumes(f) -> list[tuple[str, list["Row"]]]:
    playing = f.get("apps") or []
    return [("Apps playing now", [
        Row("slider", a["app"], a["media"], get=lambda _f, a=a: a["vol"], unit="%",
            set=lambda v, a=a: store.script("audio", "app-volume", a["id"], str(int(v)))) for a in playing
    ] or [Row("items", "Nothing plays", options=lambda f: [])])]


NOTES = [("on", "Shown"), ("1h", "Quiet for an hour"), ("1d", "Quiet for a day"), ("forever", "Always quiet"), ("off", "Never, not in the list either")]


def notes(app: str, silenced: list) -> str:
    """How the notifications of one program are treated now, as one of NOTES or in words."""
    one = next((s for s in silenced if s["app"] == app), None)
    if not one:
        return "on"
    if one["state"] == "ignored":
        return "off"
    return "forever" if one["left"] == "forever" else f"Quiet, {one['left']}"


def notes_set(app: str, how: str):
    # In the foreground, or the page is drawn again before the rule is written.
    what = {"on": ("unmute", app), "off": ("ignore", app, "forever")}.get(how, ("mute", app, how))
    return store.run("env", "BW_DETACHED=1", store.SCRIPTS / "blackwall-quiet", *what)


def note_groups(f) -> list[tuple[str, list["Row"]]]:
    """Every program there is: who spoke lately first, the others by kind. The page's search goes through all of them."""
    kinds = {}
    for a in f.get("programs") or []:
        kinds.setdefault("Said something lately" if a["kind"] == "Lately" else a["kind"], []).append(
            Row("list", a["app"], get=lambda f, n=a["app"]: notes(n, f.get("silenced") or []), set=lambda v, n=a["app"]: notes_set(n, v),
                options=NOTES, picture=a.get("image") or "blackwall-bell", words=f"notification quiet mute {a['entry']}"))
    return list(kinds.items()) or [("Programs", [Row("items", "Looking who is there", options=lambda f: [])])]


def app_groups(f) -> list[tuple[str, list["Row"]]]:
    from . import defaults
    kinds = f.get("opens") or {}
    return [("Which program opens", [
        Row("list", defaults.KINDS[k][0], get=lambda f, k=k: f["opens"][k]["now"], set=lambda v, k=k: defaults.choose(k, v),
            options=[tuple(o) for o in kinds[k]["able"]], words="default browser open with", picture=kinds[k]["now"] or "blackwall-apps") for k in defaults.KINDS if kinds.get(k, {}).get("able")]
        or [Row("items", "Nothing to choose", options=lambda f: [])])]


def said(key: str):
    return {"get": lambda f: store.voice()[key], "set": lambda v: store.set_voice(**{key: v})}


def voice_groups(f) -> list[tuple[str, list["Row"]]]:
    v = store.voice()
    ready = shutil.which("voxtype")
    engine = [Row("choice", "Speech engine", {
        "parakeet": "English, Russian and 23 more; no Georgian. Finds the language itself",
        "whisper": "On this machine, every language. Larger models hear better and are slower",
        "server": "Any server that speaks the OpenAI way, for example a Georgian model"}[v["engine"]],
        options=[("parakeet", "Parakeet"), ("whisper", "Whisper"), ("server", "Server")], **said("engine"))]
    if v["engine"] != "parakeet":
        engine.append(Row("list", "Language", options=store.VOICE_LANGUAGES, **said("language")))
    if v["engine"] == "whisper":
        engine.append(Row("choice", "Model", options=[(m, m) for m in ("base", "small", "medium", "large-v3-turbo")], **said("model")))
    if v["engine"] == "server":
        engine += [Row("text", "Address", **said("endpoint")), Row("text", "Model", **said("model"))]
    out = [] if ready else [("", [Row("button", "Voxtype is not installed", "Installs it and lets you choose a speech model",
                                      options="Set it up", set=lambda _: spawn("kitty", "--class", "blackwall-job", "env", "START_TMUX=0",
                                                                               store.SCRIPTS / "blackwall-voice", "setup"))])]
    return out + [
        ("Listening", engine),
        ("Recent setups", [Row("items", "What you used before shows up here", options=voices)]),
        ("Habits", [
            Row("switch", "Hold the key to talk", "Otherwise press once to start and once to stop", **said("hold")),
            Row("info", "Key", "Change it under Shortcuts", get=lambda f: f["kept"].get("keys", {}).get("super+z", "SUPER + Z") or "Off"),
            Row("choice", "Put the words", options=[("paste", "Paste"), ("type", "Type"), ("clipboard", "Clipboard only")], **said("output")),
            Row("switch", "Say the punctuation", "\u201cperiod\u201d becomes a full stop", **said("punctuation")),
            Row("switch", "Sounds at start and stop", **said("sounds")),
            Row("switch", "Pause music while talking", **said("pause")),
        ])]


def voices(f):
    for one in f["kept"].get("voice", {}).get("recent", []):
        yield store.voice_name(store.VOICE | one), "", [
            ("Use", lambda o=one: store.set_voice(**o)), ("Remove", lambda o=one: store.forget_voice(o))]


def performance(f: dict) -> list:
    """What Armoury Crate and G-Helper do on Windows. asusd keeps it per mode."""
    now = f.get("perf") or {}
    if not now:
        return [("Now", [Row("items", "Looking…", options=lambda f: [])])]
    fans = ", ".join(f"{name} {speed}" for name, speed in (("processor", now["fans"].get("cpu")), ("RTX", now["fans"].get("gpu")),
                                                          ("middle", now["fans"].get("mid"))) if speed)
    limits = [Row("switch", "Limits of my own", "Otherwise the laptop decides", get=lambda f: f["perf"]["own"],
                  set=lambda on: store.script("perf", "own", "on" if on else "off"), words="tdp ppt watts power")]
    if now["own"]:
        limits += [Row("slider", one["title"], lo=one["low"], hi=one["high"], unit=one["unit"], get=lambda f, n=one["now"]: n,
                       set=lambda v, n=one["name"]: store.script("perf", "limit", n, str(int(v)))) for one in now["limits"]]
    return [
        ("Now", [Row("info", "Processor", get=lambda f: f"{now['cpu']} °C"),
                 Row("info", "Fans", get=lambda f: f"{fans} turns a minute" if fans else "Off")]),
        ("Power", limits),
        ("Fans", [Row("choice", "In this mode", "Soft never stops them: charging warms the case, not the chip the fans watch", get=lambda f: f["perf"]["fans"], set=lambda v: store.script("perf", "fans", v, timeout=30),
                      options=[("quiet", "Quieter"), ("default", "As shipped"), ("soft", "Soft"), ("cool", "Cooler")], words="curve noise")]),
        ("The laptop itself", [
            Row("list", "Light on the lid", "Slash", get=lambda f: f["perf"]["slash"], set=lambda v: store.script("perf", "slash", v),
                options=[("off", "Off")] + [(m, m) for m in SLASH]),
            Row("switch", "Sound at start", get=lambda f: f["perf"]["sound"], set=lambda on: store.script("perf", "sound", "on" if on else "off")),
        ]),
    ]


SLASH = ("Static", "Bounce", "Slash", "Loading", "BitStream", "Transmission", "Flow", "Flux", "Phantom", "Spectrum", "Hazard",
         "Interfacing", "Ramp", "GameOver", "Start", "Buzzer")


def every_key(window):
    from .keyboard import Keys
    return Keys(window)


def every_sensor(window):
    from .sensors import Sensors
    return Sensors(window)


def to_sensors() -> None:
    """Never called: a button whose work has a page opens that page."""


to_sensors.page = "sensors"


def shortcut_groups() -> list[tuple[str, list["Row"]]]:
    groups: dict[str, list[Row]] = {}
    for group, key, name in store.shortcuts():
        groups.setdefault(group, []).append(Row("keys", name, options=key, words=key + " shortcut key"))
    groups["Workspaces"].append(Row("info", "Go to workspace 1 to 10", get=lambda f: "SUPER + 1 … 0"))
    groups["Workspaces"].append(Row("info", "Window to workspace 1 to 10", get=lambda f: "SUPER + SHIFT + 1 … 0"))
    groups["Workspaces"].append(Row("info", "Hidden workspaces", get=lambda f: "SUPER + F1 … F12"))
    return list(groups.items())


LAYOUTS = [("us,ge", "English, Georgian"), ("us,ru", "English, Russian"),
           ("us,ge,ru", "English, Georgian, Russian"), ("us", "English")]
SWITCH = [("grp:ctrl_alt_k_toggle", "Ctrl+Alt+K"), ("grp:alt_shift_toggle", "Alt+Shift"),
          ("grp:win_space_toggle", "Super+Space"), ("grp:caps_toggle", "Caps Lock")]


def build(laptop: bool) -> list[Page]:
    pages = [
        Page("look", "\U000f03d8", "Look", [
            ("These windows", [
                Row("switch", "Coloured pictures", "In Settings and System; off brings back the plain signs",
                    get=lambda f: f["kept"].get("ui", {}).get("pictures", True),
                    set=lambda on: store.save("ui", "pictures", None if on else False), words="logo icon"),
                Row("switch", "New tab in Chrome and Brave", "The wallpaper behind glass, the time and your sites",
                    get=lambda f: any(Path(p).exists() for p in NEW_TAB),
                    set=lambda on: store.script("newtab", "on" if on else "off", timeout=120), words="browser google page"),
            ]),
            ("Colours", [
                Row("switch", "From the wallpaper", "Off: your own, everywhere, until you choose another wallpaper",
                    get=lambda f: not store.colours_now()["own"], set=lambda on: store.own_colours(not on), words="color theme automatic custom own"),
                colour("Accent", "accent", "What is chosen, on or active"),
                colour("Background", "background", "Always dark; a light colour gives its dark shade"),
                colour("Text", "text"),
            ]),
            ("Terminal colours", [
                colour("Red", "red"), colour("Green", "green"), colour("Yellow", "yellow"),
                colour("Blue", "blue"), colour("Magenta", "magenta"), colour("Cyan", "cyan"),
            ]),
            ("Windows", [
                Row("slider", "Space between windows", opt="general:gaps_in", hi=30, unit=" px"),
                Row("slider", "Space at the screen edge", opt="general:gaps_out", hi=60, unit=" px"),
                Row("slider", "Border", opt="general:border_size", hi=8, unit=" px"),
                Row("slider", "Round corners", "Panels keep 22, so other values look less even",
                    opt="decoration:rounding", hi=40, unit=" px"),
                Row("switch", "Shadows", opt="decoration:shadow:enabled"),
                Row("slider", "Shadow size", opt="decoration:shadow:range", hi=60),
                Row("switch", "Dim the windows not in use", opt="decoration:dim_inactive"),
                Row("slider", "How much to dim them", opt="decoration:dim_strength", hi=1, step=0.05),
            ]),
            ("Blur behind panels", [
                Row("switch", "Blur", opt="decoration:blur:enabled"),
                Row("slider", "Strength", opt="decoration:blur:size", lo=1, hi=20),
                Row("slider", "Smoothness", "More passes look softer and use more power",
                    opt="decoration:blur:passes", lo=1, hi=6),
            ]),
            ("Text", [
                Row("list", "Font", "Panels, menus, Settings and notifications",
                    get=lambda f: f["kept"].get("text", {}).get("family", "Inter"), set=lambda v: store.set_text("family", v),
                    options=lambda f: [(n, n) for n in store.families()], words="family typeface"),
                Row("slider", "Text size in panels", get=lambda f: f["kept"].get("text", {}).get("size", 100),
                    set=lambda v: store.set_text("size", int(v)), lo=80, hi=140, step=5, unit="%", words="font bigger smaller"),
                Row("slider", "Text size in apps", get=lambda f: round(float(store.gsetting("text-scaling-factor") or 1) * 100),
                    set=lambda v: store.run("gsettings", "set", "org.gnome.desktop.interface", "text-scaling-factor", f"{v / 100:g}"),
                    lo=75, hi=175, step=5, unit="%", words="font bigger smaller"),
            ]),
            ("Motion", [
                Row("switch", "Animations", opt="animations:enabled"),
                Row("list", "Style", "How windows, panels and workspaces move", options=store.STYLES, words="animation bounce spring",
                    **look("motion", "style", "")),
                Row("slider", "Speed", lo=0.5, hi=2, step=0.1, unit="×", **look("motion", "speed", 1)),
                Row("list", "A window opens", options=store.WINDOWS_IN, words="animation", **look("motion", "windows", "")),
                Row("list", "Changing the workspace", options=store.WORKSPACES_IN, words="animation", **look("motion", "workspaces", "")),
                Row("slider", "Windows bend while dragged", "0 is off" + (". Off on battery" if laptop else ""), hi=100, step=5,
                    words="wobble liquid jelly", **look("motion", "wobble", 35 if laptop else 0)),
            ]),
            ("Liquid glass", [
                Row("choice", "Kind", "Sets everything below at once", options=[("", "Mine"), ("frosted", "Frosted"), ("clear", "Clear"), ("lens", "Lens"), ("prism", "Prism")],
                    get=lambda f: f["kept"].get("glass", {}).get("kind", ""), set=store.set_glass_kind, words="refraction hyprglass liquid preset"),
                *(Row("slider", title, hint, hi=100, step=5, unit="%", words="refraction hyprglass liquid",
                      get=lambda f, k=key: store.glass_now(f["kept"].get("glass", {}), laptop, k), set=lambda v, k=key: store.set_look("glass", k, int(v)))
                  for key, title, hint in (("blur", "Frost", "How much what lies behind is blurred"), ("bend", "Bending", "Like looking through a thick lens"),
                                           ("colour", "Colour at the rim", "The rainbow where light bends"), ("edge", "Width of the rim", ""),
                                           ("light", "Shine", "Light and reflections on the rim"), ("dim", "Darker behind text", "Keeps words readable over a bright wallpaper"))),
                Row("choice", "Movement", "On touch: a ripple when a window opens or gets the focus" + (". Drift rests on battery" if laptop else ""),
                    options=[("", "Off"), ("touch", "On touch"), ("drift", "Always")], words="animation light ripple", **look("glass", "move", "")),
                Row("slider", "Speed of the movement", lo=0.5, hi=2, step=0.1, unit="×", **look("glass", "speed", 1)),
            ]),
            ("Evening", [
                Row("switch", "Warm colours", "Less blue light", get=lambda f: f["night"],
                    set=lambda on: store.script("night", "on" if on else "off"), words="night light hyprsunset"),
                Row("switch", "By the clock", "Switching by hand holds until the next of the two times",
                    get=lambda f: store.night()["auto"], set=lambda on: store.set_night(auto=bool(on))),
                Row("text", "From", get=lambda f: store.night()["from"], set=lambda v: store.set_night(**{"from": v})),
                Row("text", "Until", get=lambda f: store.night()["to"], set=lambda v: store.set_night(to=v)),
                Row("slider", "Warmth", "Lower is warmer; 4300 is gentle", get=lambda f: store.night()["warmth"],
                    set=lambda v: store.set_night(warmth=int(v)), lo=2700, hi=6000, step=100, unit=" K"),
            ]),
            ("Wallpaper", [
                Row("button", "Wallpaper", "Every colour in the system follows it", options="Choose",
                    set=lambda _: spawn(store.SCRIPTS / "rofi-paper"), words="theme colour color background"),
            ]),
        ]),
        Page("display", "\U000f0379", "Display", [], more=screen_groups),
        Page("windows", "\U000f05b2", "Windows", [
            ("New windows", [
                Row("choice", "Arrange", "In a row that scrolls sideways, or floating freely",
                    get=power("windows"), set=tell("power", "windows"),
                    options=[("scroll", "Row"), ("float", "Float")]),
                Row("slider", "Column width", "Part of the screen a new column takes",
                    opt="scrolling:column_width", lo=0.25, hi=1, step=0.005),
                Row("switch", "One window fills the screen", opt="scrolling:fullscreen_on_one_column"),
            ]),
            ("Focus", [
                Row("choice", "Window in use follows the mouse", opt="input:follow_mouse",
                    options=[(0, "Click"), (1, "Hover"), (2, "Loose")]),
                Row("choice", "Move a window by a double click", "Click twice and hold the second click; on a touchpad tap, tap and stay",
                    get=lambda f: (store.DRAG | f["kept"].get("drag", {}))["where"], set=lambda v: store.set_drag("where", v),
                    options=[("anywhere", "Anywhere"), ("top", "Upper edge"), ("off", "Off")], words="drag"),
                Row("slider", "Time between the two clicks", get=lambda f: (store.DRAG | f["kept"].get("drag", {}))["ms"],
                    set=lambda v: store.set_drag("ms", int(v)), lo=150, hi=600, step=10, unit=" ms", words="double click speed"),
                Row("switch", "Resize by dragging the border", opt="general:resize_on_border"),
                Row("switch", "Snap floating windows", opt="general:snap:enabled"),
                Row("switch", "A program asking for attention gets it", opt="misc:focus_on_activate"),
            ]),
            ("Rules for one program", [
                Row("items", "", options=rules_now),
                Row("newrule", "Add a rule", "Pick a program that is open now", words="window rule float workspace"),
            ]),
        ]),
        Page("input", "\U000f030c", "Keyboard & pointer", [
            ("Keyboard", [
                Row("list", "Languages", opt="input:kb_layout", options=LAYOUTS),
                Row("text", "Other languages", "Their codes in order, for example us,de,ge", opt="input:kb_layout", words="layout"),
                Row("list", "Switch language with", opt="input:kb_options", options=SWITCH),
                Row("slider", "Repeat speed", opt="input:repeat_rate", lo=10, hi=80, unit="/s"),
                Row("slider", "Repeat starts after", opt="input:repeat_delay", lo=150, hi=1000, step=10, unit=" ms"),
                Row("switch", "Num Lock on at start", opt="input:numlock_by_default"),
            ]),
            ("Mouse", [
                Row("slider", "Speed", opt="input:sensitivity", lo=-1, hi=1, step=0.05),
                Row("choice", "Acceleration", opt="input:accel_profile",
                    options=[("[[EMPTY]]", "Device"), ("adaptive", "Adaptive"), ("flat", "Flat")]),
                Row("switch", "Left-handed", opt="input:left_handed"),
                Row("list", "Pointer", get=lambda f: f["kept"].get("pointer", {}).get("theme") or store.gsetting("cursor-theme"),
                    options=lambda f: [(n, n) for n in store.pointers()], set=lambda v: store.set_pointer(theme=v),
                    words="cursor theme"),
                Row("slider", "Pointer size", get=lambda f: f["kept"].get("pointer", {}).get("size", 24),
                    set=lambda v: store.set_pointer(size=v), lo=16, hi=64, step=4, unit=" px"),
                Row("slider", "Hide the pointer after", "0 keeps it visible",
                    opt="cursor:inactive_timeout", hi=30, unit=" s"),
            ]),
        ]),
        Page("keys", "\U000f0313", "Shortcuts", [
            ("Your own", [
                Row("items", "", options=own_shortcuts),
                Row("newkey", "Add a shortcut", words="custom bind"),
            ])] + shortcut_groups(), whole=every_key),
        Page("net", "\U000f05a9", "Network", [
            ("Wi-Fi", [
                Row("switch", "Wi-Fi", get=lambda f: f["net"].get("wifi", {}).get("on"),
                    set=toggle("net", "wifi-toggle")),
                Row("items", "", options=wifi),
            ]),
            ("Bluetooth", [
                Row("switch", "Bluetooth", get=lambda f: f["net"].get("bt", {}).get("on"),
                    set=toggle("net", "bt-toggle")),
                Row("items", "", options=bluetooth),
            ]),
            ("Tailscale", [
                Row("switch", "Connected", "Your own machines, from anywhere",
                    get=lambda f: f["vpn"].get("ts", {}).get("up"), set=toggle("net", "vpn-toggle"), words="vpn"),
                Row("info", "Address", get=lambda f: f["vpn"].get("ts", {}).get("ip")),
                Row("switch", "Its names for machines", "MagicDNS", get=lambda f: f["vpn"].get("ts", {}).get("dns"),
                    set=lambda on: store.run(Path.home() / ".local/bin/tailscale", "set", f"--accept-dns={str(bool(on)).lower()}")),
                Row("switch", "Networks shared by other machines", get=lambda f: f["vpn"].get("ts", {}).get("routes"),
                    set=lambda on: store.run(Path.home() / ".local/bin/tailscale", "set", f"--accept-routes={str(bool(on)).lower()}")),
            ]),
        ], more=net_groups),
        Page("sound", "\U000f057e", "Sound", [
            ("Volume", [
                Row("slider", "Speaker", get=lambda f: f["audio"]["sink"]["vol"], set=volume("SINK"), unit="%"),
                Row("switch", "Speaker muted", get=lambda f: f["audio"]["sink"]["mute"], set=toggle("audio", "mute-sink")),
                Row("slider", "Microphone", get=lambda f: f["audio"]["source"]["vol"], set=volume("SOURCE"), unit="%"),
                Row("switch", "Microphone muted", get=lambda f: f["audio"]["source"]["mute"], set=toggle("audio", "mute-source")),
            ]),
            ("Devices", [
                Row("list", "Play through", get=default_device("sinks"), set=tell("audio", "set-sink"),
                    options=devices("sinks"), words="speaker headphones output"),
                Row("list", "Record from", get=default_device("sources"), set=tell("audio", "set-source"),
                    options=devices("sources"), words="microphone input"),
            ]),
        ], more=app_volumes),
        Page("voice", "\U000f036c", "Dictation", [], more=voice_groups),
        Page("notify", "\U000f009a", "Notifications", [
            ("", [
                Row("switch", "Do not disturb", "Nothing pops up; the list still collects it",
                    get=lambda f: f["dnd"],
                    set=lambda on: store.script("quiet", "dnd", "on" if on else "off")),
                Row("switch", "Wait during full screen", "Not for terminals. Urgent ones still show",
                    get=lambda f: store.QUIET_FULL.exists(), set=store.quiet_fullscreen, words="video film game"),
            ]),
            ("Sharing the screen", [
                Row("switch", "Keep private things private", "Notifications wait in the list, password windows are a black box",
                    get=lambda f: not store.SHARE_ALL.exists(), set=store.hide_private, words="privacy bitwarden record"),
                Row("button", "Forget who may share again", "Some programs may share the screen again without asking. After this they all ask",
                    options="Forget", set=lambda _: store.forget_shares(), words="screen share remember permission revoke"),
            ]),
        ], more=note_groups),
        Page("apps", "\U000f003b", "Programs", [
            ("One program", [
                Row("oneapp", "Everything about", "What it opens, its notifications, how it starts, its windows and rights",
                    words="app permission default notification workspace"),
            ]),
        ], more=app_groups),
        Page("clock", "\U000f0954", "Clock", [
            ("Here", [
                Row("info", "Time zone", get=lambda f: f["zone"].replace("_", " ")),
            ]),
            ("Clocks in the panel", [
                Row("items", "", options=cities),
                Row("button", "Another city", options="Add", words="world clock time zone",
                    set=lambda _: spawn(store.SCRIPTS / "blackwall-clocks", "prompt-add")),
            ]),
        ]),
        Page("start", "\U000f0425", "Start & sharing", [
            ("After a restart", [
                Row("switch", "Open my apps again", "Same workspaces, places and tmux sessions",
                    get=lambda f: bool(f["reopen"].get("on")),
                    set=lambda on: store.script("reopen", "on" if on else "off")),
            ]),
            ("Open at login", [
                Row("items", "", options=start_now),
                Row("newstart", "Add an app", words="autostart startup"),
            ]),
            ("Between machines", [
                Row("switch", "Show up in LocalSend", "Phones and computers nearby can send you files",
                    get=lambda f: f["share"].get("localsend", {}).get("on"),
                    set=lambda on: store.script("share", "receive", "on" if on else "off")),
                Row("button", "Send files", options="Choose", set=lambda _: spawn(store.SCRIPTS / "blackwall-share", "send")),
            ]),
            ("Projects", [
                Row("switch", "Pull new commits by itself", "Otherwise you are only told about them",
                    get=power("autopull"), set=toggle("power", "autopull", "toggle")),
            ]),
            ("Shared folder", [
                Row("choice", "Keep in step with the other machines", "~/Downloads/shared",
                    get=lambda f: f["share"].get("sync", {}).get("mode"), set=tell("share", "sync"),
                    options=[("both", "Both ways"), ("send", "Send"), ("receive", "Receive"), ("off", "Off")]),
            ]),
        ]),
        Page("sensors", "\U000f050f", "Sensors", [
            ("", [Row("button", "Temperatures, fans and power", "Every sensor of this machine, live", options="Open", set=to_sensors,
                      words="heat hot warm temperature cpu gpu ssd rpm watts load memory hwinfo monitor speed")])], whole=every_sensor),
        Page("all", "\U000f0493", "Everything else", []),
    ]
    if laptop:
        next(p for p in pages if p.key == "input").groups.append(("Touchpad", [
            Row("switch", "Natural scrolling", "The page follows the fingers", opt="input:touchpad:natural_scroll"),
            Row("switch", "Tap to click", opt="input:touchpad:tap-to-click"),
            Row("switch", "Off while typing", opt="input:touchpad:disable_while_typing"),
            Row("slider", "Scroll speed", opt="input:touchpad:scroll_factor", lo=0.1, hi=3, step=0.1),
        ]))
        pages[1] = Page("display", "\U000f0379", "Display", [
            ("Built-in screen", [
                Row("slider", "Brightness", get=lambda f: f["brightness"], set=tell("power", "brightness"), lo=1, unit="%"),
                Row("list", "Size of everything", "Only sizes that stay sharp on this screen", get=power("scale"), set=tell("power", "scale"),
                    options=lambda f: [(s, sized(s)) for s in f["power"]["scales"]], words="scale zoom"),
                Row("list", "Refresh rate", "Automatic follows the charger", get=power("refresh"), set=tell("power", "refresh"),
                    options=lambda f: [("auto", "Automatic")] + hertz(f)),
                Row("list", "Automatic, on battery", get=lambda f: f["kept"].get("power", {}).get("hz_battery", 60),
                    set=lambda v: hertz_on("hz_battery", v), options=lambda f: hertz(f), words="refresh hz"),
                Row("list", "Automatic, on the charger", get=lambda f: f["kept"].get("power", {}).get("hz_charger", max(f["power"]["rates"])),
                    set=lambda v: hertz_on("hz_charger", v), options=lambda f: hertz(f), words="refresh hz"),
                Row("choice", "Effects", "Calm draws less and saves battery",
                    get=power("effects"), set=tell("power", "effects"),
                    options=[("auto", "Automatic"), ("rich", "Rich"), ("calm", "Calm")]),
            ]),
        ], more=screen_groups)
        pages.insert(5, Page("perf", "\U000f04c5", "Performance", [
            ("", [
                Row("choice", "Mode", "Everything below belongs to the mode chosen here", get=power("mode"), set=tell("power", "mode"),
                    options=[("quiet", "Silent"), ("balanced", "Balanced"), ("turbo", "Turbo")], words="rog g-helper armoury"),
            ])], more=performance))
        pages.insert(6, Page("power", "\U000f0079", "Power & battery", [
            ("Now", [
                Row("info", "Battery", get=lambda f: "{percent}%, {status}".format(**f["power"]["battery"]).lower()
                    if f["power"].get("battery") else "unknown"),
                Row("info", "Battery health", get=lambda f: f"{f['power'].get('battery', {}).get('health', '?')}%"),
                Row("info", "RTX", get=lambda f: "awake" if f["power"].get("rtx", {}).get("awake") else "asleep"),
            ]),
            ("Performance", [
                Row("choice", "Mode", get=power("mode"), set=tell("power", "mode"),
                    options=[("quiet", "Quiet"), ("balanced", "Balanced"), ("turbo", "Turbo")]),
                Row("choice", "On battery it starts with", get=lambda f: f["modes"].get("battery"), set=tell("power", "mode-on", "battery"),
                    options=[("quiet", "Quiet"), ("balanced", "Balanced"), ("turbo", "Turbo")], words="mode profile"),
                Row("choice", "On the charger it starts with", get=lambda f: f["modes"].get("charger"), set=tell("power", "mode-on", "charger"),
                    options=[("quiet", "Quiet"), ("balanced", "Balanced"), ("turbo", "Turbo")], words="mode profile"),
                Row("choice", "Local AI", get=power("ai", "policy"), set=tell("power", "ai"),
                    options=[("demand", "When needed"), ("keep", "Keep loaded")]),
                Row("switch", "Keep awake", "No sleep or black screen; it still dims after 15 minutes and locks",
                    get=power("awake"), set=toggle("power", "awake", "toggle")),
            ]),
            ("Last 24 hours", [
                Row("chart", "Battery"),
            ]),
            ("Using the processor now", [Row("items", "", options=busiest)]),
            ("Battery used while asleep", [Row("items", "Nothing yet. Every sleep longer than a minute shows up here.", options=sleeps)]),
            ("When the laptop is not touched", [
                Row("slider", "Dim the screen, on battery", "0 is never", hi=60, step=0.5, **minutes("dim")),
                Row("slider", "Never darker than", "Dimming, saving battery and the brightness keys all stop here", lo=9, hi=100, unit="%",
                    **kept("power", "lowest", 9), words="minimum lowest brightness"),
                Row("slider", "Dim it to", lo=1, hi=80, unit="%", **kept("power", "dim_to", 10)),
                Row("slider", "Lock, on battery", lo=1, hi=120, step=0.5, **minutes("lock_battery")),
                Row("slider", "Sleep, on battery", "0 is never", hi=240, step=1, **minutes("sleep")),
                Row("slider", "Lock, on the charger", lo=1, hi=240, step=1, **minutes("lock_charger")),
                Row("slider", "Sleep, on the charger", "0 is never", hi=480, step=5, **minutes("sleep_charger")),
                Row("slider", "Keyboard light off, on battery", "0 is never", get=lambda f: f["idle"].get("keys_off"),
                    set=lambda v: store.set_idle("keys_off", v), hi=600, step=5, unit=" s"),
            ]),
            ("When the battery runs low", [
                Row("text", "Tell me at", "Percent, as many as you like", **kept("power", "warn", "20, 10, 5"), words="warning notification"),
                Row("slider", "Save hard below", "Blur, shadows and keyboard light off, screen dimmer. 0 never does it",
                    hi=60, step=5, unit="%", **kept("power", "saver", 25)),
                Row("slider", "Screen not brighter than", lo=10, hi=100, step=5, unit="%",
                    **kept("power", "saver_brightness", 40)),
            ]),
            ("Battery care", [
                Row("slider", "Stop charging at", "80% or less keeps the battery healthy for years",
                    get=lambda f: f["power"]["battery"]["limit"], set=tell("power", "charge"), lo=20, hi=100, step=1, unit="%",
                    words="limit"),
                Row("button", "Charge to 100% once", "The next charge only, then the limit is back", options="Once",
                    set=lambda _: store.script("power", "charge", "full"), words="full"),
            ]),
            ("Keyboard light", [
                Row("choice", "Colour", get=power("keys"), set=tell("power", "keyboard"),
                    options=[("wallpaper", "Wallpaper"), ("white", "White")]),
                Row("text", "Its own colour", "For example #ff8800", get=lambda f: f["power"]["keys"] if f["power"]["keys"][0] == "#" else "",
                    set=lambda v: store.script("power", "keyboard", v if v.startswith("#") else "#" + v)),
                Row("choice", "Movement", get=power("keys_effect"), set=tell("power", "keyboard", "effect"),
                    options=[("static", "Still"), ("breathe", "Breathe"), ("rainbow", "Rainbow")], words="animation aura effect"),
                Row("slider", "Brightness", "0 is off", get=power("light"), set=lambda v: store.script("power", "keyboard", "level", int(v)), hi=3),
            ]),
            ("Login", [
                Row("switch", "Straight to the desktop", "After the disk password",
                    get=power("autologin"), set=toggle("power", "autologin", "toggle")),
            ]),
        ]))
    return pages


SECTIONS = {"general": "Windows", "decoration": "Decoration", "input": "Input", "misc": "Other",
            "cursor": "Pointer", "binds": "Shortcuts' behaviour", "xwayland": "Old X11 apps",
            "render": "Drawing", "dwindle": "Tiling", "master": "Master layout", "scrolling": "Row layout",
            "group": "Window groups", "gestures": "Gestures", "animations": "Animations", "debug": "Debugging",
            "ecosystem": "Hyprland itself", "opengl": "OpenGL", "layout": "Layout", "quirks": "Workarounds"}


def short(value: float) -> float:
    return struct.unpack("f", struct.pack("f", value))[0]


def everything(options: dict[str, dict]) -> list[tuple[str, list[Row]]]:
    """A row for every option Hyprland has, from its own description."""
    groups: dict[str, list[Row]] = {}
    for name, d in options.items():
        first, _, rest = name.replace(".", ":").partition(":")
        title = rest.replace(":", " › ").replace("_", " ").capitalize()
        hint, value = (d.get("description") or "").strip(), d.get("current", d.get("default"))
        if isinstance(d.get("map"), dict) and d["map"]:
            pairs = [(v, str(k)) for k, v in d["map"].items()] if all(
                isinstance(v, int) for v in d["map"].values()) else [(k, str(v)) for k, v in d["map"].items()]
            row = Row("list", title, hint, opt=name, options=pairs)
        elif isinstance(value, bool):
            row = Row("switch", title, hint, opt=name)
        elif isinstance(value, (int, float)) and d.get("max") is not None and d["max"] - (d.get("min") or 0) <= 5000:
            whole = isinstance(d.get("default"), int)
            lo, hi, step = d.get("min") or 0, d["max"], 1 if whole else 0.01
            # Hyprland keeps its limits as short floats: its 1.9 is a hair below 1.9.
            hi -= step * (short(hi) < hi)
            lo += step * (short(lo) > lo)
            row = Row("slider", title, hint, opt=name, lo=lo, hi=hi, step=step)
        else:
            row = Row("text", title, hint, opt=name)
        row.words = name
        groups.setdefault(SECTIONS.get(first, first.capitalize()), []).append(row)
    return list(groups.items())
