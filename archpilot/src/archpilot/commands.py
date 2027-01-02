"""The `:` command line.

Parsing lives here rather than in the window so it can be tested without a
display, and so the same vocabulary could be reached from the CLI later.

Each command returns an intent - a small dict the frontend acts on - rather
than doing anything itself. That keeps the parser pure and the side effects in
one place.
"""

from __future__ import annotations

from dataclasses import dataclass

MODELS = ("haiku", "sonnet", "opus", "fable")
EFFORTS = ("off", "low", "medium", "high", "xhigh", "max", "ultra")
MODES = ("ask", "bypass", "action")
ENGINES = ("claude", "codex", "opencode", "local")


@dataclass(frozen=True)
class Intent:
    kind: str
    args: dict
    message: str = ""

    @property
    def failed(self) -> bool:
        return self.kind == "error"


def _error(message: str) -> Intent:
    return Intent("error", {}, message)


#: name -> (aliases, one-line help). Used for completion and for `:help`.
COMMANDS = {
    "new":     (("n",),        "start a fresh conversation"),
    "model":   (("m",),        f"switch model: {' '.join(MODELS)}"),
    "effort":  (("e",),        f"switch effort: {' '.join(EFFORTS)}"),
    "mode":    (("t",),        f"switch mode: {' '.join(MODES)}"),
    "engine":  ((),            f"switch engine: {' '.join(ENGINES)}"),
    "history": (("h", "hist"), "search past prompts"),
    "chats":   ((),            "chats of the local AI, also those of Open WebUI and the terminal"),
    "screen":  ((),            "show the model your screen: attaches a picture of it"),
    "picture": (("pic",),      "make a picture: :picture a fox in the snow; attach one to change it"),
    "song":    ((),            "make music: :song calm piano, rain"),
    "say":     (("voice",),    "read a text aloud, Georgian or English: :say text"),
    "video":   ((),            "make a short video; attach a picture to start from"),
    "enlarge": ((),            "make the attached picture or video larger and sharper"),
    "load":    ((),            "load the laptop's model now"),
    "unload":  ((),            "unload it: frees the graphics card and memory"),
    "webui":   ((),            "open Open WebUI"),
    "translate": (("tr",),     "translate the selected text: :translate [language]"),
    "sessions": (("s",),       "browse Claude Code sessions"),
    "export":  (("w",),        "write the conversation to a file"),
    "copy":    (("y",),        "copy the whole conversation"),
    "mcp":     ((),            "enable/disable an MCP server: :mcp chrome on"),
    "cancel":  (("stop",),     "stop the running turn"),
    "tabnew":  (("tn",),       "open another conversation in a tab"),
    "tabclose": (("tc",),      "close this tab"),
    "quit":    (("q",),        "close the window"),
    "help":    (("?",),        "list commands"),
}


#: Commands for the laptop's own models; these also work from the message field.
LAPTOP = ("picture", "song", "say", "video", "enlarge", "load", "unload", "webui")


def resolve(name: str) -> str:
    """Full command name for a typed word, or "" if it matches nothing.

    H3: the old comment claimed `:mod` is `:model` — wrong, `model` and
    `mode` share the prefix so it is ambiguous and matches nothing.
    """
    lowered = name.lower()
    if lowered in COMMANDS:
        return lowered
    for full, (aliases, _help) in COMMANDS.items():
        if lowered in aliases:
            return full
    # Unambiguous prefix, as vim does (`:mod` is ambiguous: model/mode).
    matches = [full for full in COMMANDS if full.startswith(lowered)]
    return matches[0] if len(matches) == 1 else ""


def complete(prefix: str) -> list[str]:
    return sorted(name for name in COMMANDS if name.startswith(prefix))


def parse(line: str, models: tuple[str, ...] | None = None) -> Intent:
    """Turn a typed `:` line into an intent.

    `models` is what `:model` accepts. It defaults to Claude's names; the
    window passes Codex's list while that engine is active, because the two
    share no model names at all.
    """
    parts = line.strip().split()
    if not parts:
        return _error("")

    name = resolve(parts[0].lower())
    if not name:
        return _error(f"not a command: {parts[0]}")
    rest = parts[1:]

    if name in ("new", "history", "chats", "screen", "sessions", "cancel", "quit", "help", "copy"):
        return Intent(name, {})

    if name in LAPTOP[5:]:
        return Intent("laptop", {"do": name})

    if name in LAPTOP:
        words = line.strip()[len(parts[0]):].strip()
        if not words and name != "enlarge":
            return _error(f"usage: :{name} what it should be" if name != "say" else "usage: :say the text")
        maker = {"picture": "flux", "song": "ace-music", "video": "h3-video", "enlarge": "",
                 "say": "natia" if any("\u10a0" <= c <= "\u10ff" for c in words) else "phonon"}[name]
        return Intent("make", {"model": maker, "text": words})

    if name == "translate":
        return Intent(name, {"to": " ".join(rest)})

    if name in ("tabnew", "tabclose"):
        return Intent("tab", {"action": "new" if name == "tabnew" else "close"})

    if name == "model":
        choices = tuple(models) if models else MODELS
        if not rest:
            return _error("usage: :model " + "|".join(choices))
        # H3: values are case-insensitive — `:model Opus` used to fail with
        # "unknown model" while `:Model` (the command) parsed fine.
        lowered = [c.lower() for c in choices]
        if rest[0].lower() not in lowered:
            return _error(f"unknown model: {rest[0]}")
        return Intent("set", {"field": "model",
                              "value": choices[lowered.index(rest[0].lower())]})

    if name == "engine":
        if not rest:
            return _error("usage: :engine " + "|".join(ENGINES))
        if rest[0] not in ENGINES:
            return _error(f"unknown engine: {rest[0]}")
        return Intent("set", {"field": "engine", "value": rest[0]})

    if name == "effort":
        if not rest:
            return _error("usage: :effort " + "|".join(EFFORTS))
        lowered = [c.lower() for c in EFFORTS]
        if rest[0].lower() not in lowered:
            return _error(f"unknown effort: {rest[0]}")
        return Intent("set", {"field": "effort",
                              "value": EFFORTS[lowered.index(rest[0].lower())]})

    if name == "mode":
        if not rest:
            return _error("usage: :mode " + "|".join(MODES))
        if rest[0].lower() not in MODES:
            return _error(f"unknown mode: {rest[0]}")
        return Intent("set", {"field": "mode", "value": rest[0].lower()})

    if name == "export":
        return Intent("export", {"path": rest[0] if rest else ""})

    if name == "mcp":
        if len(rest) < 1:
            return _error("usage: :mcp <server> [on|off]")
        state = rest[1] if len(rest) > 1 else "on"
        if state not in ("on", "off"):
            return _error("usage: :mcp <server> [on|off]")
        return Intent("mcp", {"server": rest[0], "enable": state == "on"})

    return _error(f"not a command: {parts[0]}")


def help_lines() -> list[str]:
    return [f":{name:9} {help_text}" for name, (_a, help_text) in COMMANDS.items()]


#: Every key the window binds, grouped for display. Kept here beside the
#: command table so `:help` has one source for both halves and they cannot
#: drift apart the way a hand-written help screen always does.
KEYBINDINGS: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    ("editing", (
        ("i a o", "insert before / after / on a new line"),
        ("escape", "back to normal mode"),
        ("esc esc", "stop a running answer and take the prompt back"),
        ("h j k l", "move by character and line"),
        ("w b e", "move by word"),
        ("0 ^ $", "start / first word / end of line"),
        ("gg G", "top / bottom of the prompt"),
        ("ctrl-d ctrl-u", "half a page down / up"),
        ("d c y + motion", "delete, change, yank"),
        ("diw daw ciw", "word text objects (inner / a word)"),
        ("dd cc yy", "whole line"),
        ("p P", "paste after / before"),
        ("u ctrl-r", "undo / redo a whole edit"),
        ("v V ctrl-v", "visual, line, block"),
        ("ctrl-v then j/k", "extend the block down / up a line"),
        ("ctrl-v then i a c r", "type, append, change or replace on every line"),
        ("ctrl-v then d x y", "delete or yank the rectangle"),
        ("ctrl-a", "select the whole prompt"),
        ("q{reg} … q", "record a macro; @{reg} plays it, @@ repeats"),
        ("ctrl-shift-v", "paste from the system clipboard"),
    )),
    ("sending", (
        ("enter", "send"),
        ("shift+enter", "new line"),
        ("up down", "walk back through messages already sent"),
        ("super+enter", "run the command the answer proposed"),
    )),
    ("multiple cursors", (
        ("ctrl-n", "select this word, again for each next occurrence"),
        ("ctrl-up ctrl-down", "add a cursor on the line above / below"),
        ("c d x y", "change, delete or yank at every cursor"),
        ("w b e 0 $", "move every cursor on its own line"),
        ("i a I A", "type at the start / end of every cursor"),
        ("escape", "leave typing but keep the cursors; again to drop them"),
    )),

    ("moving around", (
        ("tab", "switch between the input and the chat"),
        ("j k", "select a message (in the chat)"),
        ("y", "copy the selected message"),
        ("u", "continue from the selected message"),
        ("ctrl-h", "search past chats"),
        ("r", "rename a chat (in history)"),
    )),
    ("the window", (
        ("shift+tab", "ask / bypass / act"),
        ("ctrl+tab", "change model"),
        ("alt+tab", "change effort"),
        ("ctrl+alt+tab", "who answers: claude, codex, opencode, local"),
        ("ctrl-t", "new chat"),
        ("ctrl-w", "close this tab"),
        ("ctrl-backspace", "delete the previous word (insert mode)"),
        ("alt+1..9", "jump to a tab"),
        ("gt gT", "next / previous tab"),
        ("ctrl-c", "stop the running turn"),
        ("ZZ", "close the window"),
        (":", "command line"),
    )),
)


def describe(name: str) -> str:
    """One-line help for a command, or "" if there is no such command."""
    entry = COMMANDS.get(resolve(name) or name)
    return entry[1] if entry else ""


def suggestions(line: str) -> list[tuple[str, str]]:
    """(command, help) pairs matching what has been typed so far.

    Matches on the FIRST word only: once a command is complete the rest of the
    line is its arguments, and continuing to filter on it would empty the list
    exactly when the user is midway through typing a value.
    """
    head = (line or "").split(" ")[0]
    if " " in (line or ""):
        full = resolve(head)
        return [(full, COMMANDS[full][1])] if full else []
    return [(name, COMMANDS[name][1]) for name in complete(head)]
