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

        env = {**os.environ, "XDG_CACHE_HOME": str(root / "cache")}
        # The same walk as derive_palette() in scripts/setwall.
        attempts = [["--backend", "thumb"]]
        attempts += [["--backend", "thumb", "--threshold", t] for t in "521"]
        attempts += [[]] + [["--threshold", t] for t in "521"]
        for extra in attempts:
            try:
                done = subprocess.run(
                    ["wallust", "run", str(image), "--config-dir", str(root),
                     "--skip-sequences", "--quiet", *extra],
                    env=env, capture_output=True, timeout=60,
                )
            except (OSError, subprocess.SubprocessError):
                return None
            if done.returncode == 0 and out.is_file():
                return json.loads(out.read_text())
    return None
