"""Ask wallust for a wallpaper's palette without applying anything.

Used by `blackwall-theme --explain IMAGE`. wallust runs against a throwaway
config and cache, with terminal sequences off, so nothing on the desktop or in
~/.config changes.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import tomllib
from pathlib import Path

REPO_CONFIG = Path(__file__).resolve().parent.parent.parent / "wallust"


def shades(image: Path, out: Path) -> bool:
    """A picture of one or two colours has no palette to find, and wallust
    refuses it. This is its average colour from nearly black to nearly white,
    in the picture's place; repair.py makes the hues that are still missing."""
    mean = subprocess.run(["magick", f"{image}[0]", "-resize", "1x1!", "-alpha", "off", "-colorspace", "sRGB",
                           "-depth", "8", "rgb:-"], capture_output=True, timeout=60).stdout
    if len(mean) != 3:
        return False
    steps = [i / 17 for i in range(1, 17)]
    ramp = bytes(round(c * t * 2 if t < 0.5 else c + (255 - c) * (t * 2 - 1))
                 for _ in range(16) for t in steps for _ in range(16) for c in mean)
    drawn = subprocess.run(["magick", "-size", "256x16", "-depth", "8", "rgb:-", "-scale", "256x256!", str(out)],
                           input=ramp, capture_output=True, timeout=60)
    return drawn.returncode == 0


def derive(image: Path) -> dict | None:
    """The raw palette setwall would get for `image`, or None."""
    settings = tomllib.loads((REPO_CONFIG / "wallust.toml").read_text())
    with tempfile.TemporaryDirectory(prefix="blackwall-wallust-") as tmp:
        root = Path(tmp)
        out = root / "palette.json"
        (root / "templates").mkdir()
        template = (REPO_CONFIG / "templates" / "palette.json").read_text()
        (root / "templates" / "palette.json").write_text(template)
        lines = [f"{key} = {json.dumps(value)}"
                 for key, value in settings.items() if key != "templates"]
        lines += ["[templates.palette]", 'template = "palette.json"',
                  f"target = {json.dumps(str(out))}"]
        (root / "wallust.toml").write_text("\n".join(lines) + "\n")

        def run(source: Path, *extra: str) -> dict | None:
            done = subprocess.run(
                ["wallust", "run", str(source), "--config-dir", str(root),
                 "--skip-sequences", "--quiet", *extra],
                env=env, capture_output=True, timeout=60,
            )
            return json.loads(out.read_text()) if done.returncode == 0 and out.is_file() else None

        env = {**os.environ, "XDG_CACHE_HOME": str(root / "cache")}
        # The same walk as derive_palette() in scripts/setwall.
        attempts = [["--backend", "thumb"]]
        attempts += [["--backend", "thumb", "--threshold", t] for t in "521"]
        attempts += [[]] + [["--threshold", t] for t in "521"]
        try:
            for extra in attempts:
                if found := run(image, *extra):
                    return found
            helped = root / "shades.png"
            return run(helped, "--threshold", "1") if shades(image, helped) else None
        except (OSError, subprocess.SubprocessError):
            return None
