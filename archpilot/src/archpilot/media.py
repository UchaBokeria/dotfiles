"""Pictures, sound and video the local AI made, found in the text of an answer.

Answers name them the way Open WebUI shows them: a markdown picture, or <audio> and
<video> around an address of ai-gateway. The files behind are on this laptop, so the
window shows them itself. Only what lies in ~/ai/out counts: a text can name anything.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

OUT = Path.home() / "ai" / "out"
_ADDRESS = r"https?://(?:localhost|127\.0\.0\.1)(?::\d+)?/ai/files/([^\s)<>\"]+)"
_SHOWN = re.compile(rf"!\[[^\]]*\]\({_ADDRESS}\)|<(audio|video)>\s*{_ADDRESS}\s*</\2>")
KINDS = {"picture": (".png", ".jpg", ".jpeg", ".webp"), "sound": (".wav", ".mp3", ".flac", ".ogg"),
         "video": (".mp4", ".webm", ".mkv")}


def kind(path: str) -> str:
    return next((name for name, ends in KINDS.items() if path.lower().endswith(ends)), "")


def split(answer: str) -> tuple[str, list[str]]:
    """The text without them, and their paths."""
    found: list[str] = []

    def take(match: re.Match) -> str:
        path = (OUT / unquote(match[1] or match[3])).resolve()
        if not (path.is_relative_to(OUT.resolve()) and path.is_file() and kind(path.name)):
            return match[0]
        if str(path) not in found:
            found.append(str(path))
        return ""
    text = _SHOWN.sub(take, answer)
    return (re.sub(r"\n{3,}", "\n\n", text).strip(), found) if found else (answer, [])
