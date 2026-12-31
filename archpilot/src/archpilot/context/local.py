"""Chats of the local AI: those started here, and through Open WebUI all others.

Ours are files (engine/local.py: TALKS). Open WebUI is asked through `ai-turn`,
because only ~/ai knows how to talk to it.
"""

from __future__ import annotations

import json
import subprocess

from ..engine import local as engine

#: Prefix of an entry that lives in Open WebUI and has not been opened here.
WEBUI = "webui:"


def _load(path) -> dict:
    try:
        found = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _words(message: dict) -> str:
    content = message.get("content") or ""
    if isinstance(content, str):
        return content
    return "\n".join(p.get("text", "") for p in content if p.get("type") == "text")


def turns(key: str) -> list[dict]:
    """The exchanges of a chat kept here, shaped like Session.turns."""
    if "/" in key or not key:
        return []
    out: list[dict] = []
    for message in _load(engine.talk_file(key)).get("messages") or []:
        if message.get("role") == "user":
            out.append({"prompt": _words(message), "answer": "", "actions": [],
                        "took": 0.0, "engine": "local"})
        elif out:
            out[-1]["answer"] = _words(message)
    return out


def recent() -> list:
    from .history import Entry

    out = []
    for path in engine.TALKS.glob("*.json") if engine.TALKS.is_dir() else ():
        talk = _load(path)
        asked = next((_words(m) for m in talk.get("messages") or [] if m.get("role") == "user"), "")
        if asked:
            out.append(Entry(prompt=" ".join(asked.split())[:200], session_id=path.stem,
                             cwd="", timestamp=float(talk.get("at") or 0)))
    return out


def webui(*, start: bool = False) -> list:
    """What Open WebUI has beyond that. Blocks: call it off the main thread.

    Without `start` a sleeping Open WebUI stays asleep and the list is empty.
    """
    from .history import Entry

    if not engine.available():
        return []
    try:
        done = subprocess.run([str(engine.binary()), "--chats", *(() if start else ("awake",))],
                              capture_output=True, text=True, timeout=120 if start else 10)
        found = json.loads(done.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    here = {_load(p).get("id") for p in engine.TALKS.glob("*.json")} if engine.TALKS.is_dir() else set()
    return [Entry(prompt=str(c.get("title") or "chat"), session_id=WEBUI + str(c["id"]), cwd="",
                  timestamp=float(c.get("at") or 0))
            for c in found if isinstance(c, dict) and c.get("id") and c["id"] not in here]


def fetch(id: str) -> str:
    """Brings a chat of Open WebUI here; returns the key it has here, or ""."""
    try:
        done = subprocess.run([str(engine.binary()), "--load", id], capture_output=True, text=True, timeout=120)
        return str(json.loads(done.stdout).get("key") or "")
    except (OSError, ValueError, subprocess.SubprocessError, AttributeError):
        return ""
