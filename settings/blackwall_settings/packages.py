"""Names of packages: what there is, and what somebody typing means."""
from __future__ import annotations

import re

MOST = 60           # suggestions shown at once; drawing more is what takes time


def available(listing: str, names: str) -> dict[str, tuple[str, str]]:
    """name: (from, about). Arch from `pacman -Ss`, the AUR by name from `yay -Pc`."""
    found = {}
    lines = listing.splitlines()
    for head, about in zip(lines, lines[1:]):
        if m := re.match(r"^([\w.+-]+)/(\S+) ", head):
            found.setdefault(m[2], (m[1], about.strip()))
    for line in names.splitlines():
        name, _, place = line.partition("\t")
        if place == "AUR":
            found.setdefault(name, ("aur", ""))
    return found


def rank(name: str, about: str, words: list[str]) -> int | None:
    """Smaller is better; None when a word is nowhere."""
    first, low = words[0], name.lower()
    rest = f"{low} {about.lower()}"
    if not all(w in rest for w in words):
        return None
    whole = "-".join(words)
    if low in (first, whole) and (len(words) == 1 or low == whole):
        return 0
    if low.startswith((first, whole)):
        return 1
    if f"-{first}" in low:
        return 2
    return 3 if first in low else 4


def suggest(everything: dict, text: str, most: int = MOST) -> list[str]:
    """Best names first. There are 150,000, and this runs at every key."""
    words = text.lower().split()
    if not words:
        return []
    first = words[0]
    # Names alone are quick to go through; descriptions are asked only for longer words.
    if len(text.strip()) < 3:
        pool = [n for n in everything if n.startswith(first)]
    else:
        pool = [n for n, (_p, about) in everything.items() if first in n or (about and first in about.lower())]
    hits = []
    for name in pool:
        place, about = everything[name]
        if (r := rank(name, about, words)) is not None:
            hits.append((r, place == "aur", len(name), name))
    return [h[3] for h in sorted(hits)[:most]]


def complete(names: list[str], text: str) -> str:
    """What Tab adds: up to where the suggestions part, or the first of them."""
    fits = [n for n in names if n.lower().startswith(text.lower())]
    if not text or not fits:
        return text
    common = fits[0]
    for name in fits[1:]:
        while not name.startswith(common):
            common = common[:-1]
    return common if len(common) > len(text) else fits[0]
