"""Keep the suite away from the machine it runs on.

ArchPilot reads and writes the user's config, state, runtime dir, rofi theme
and compositor. A test that reaches any of them edits the live desktop: the
engine-switch tests once rewrote ~/.config/archpilot/config.toml with their
fixture models. So every location is redirected to a throwaway directory
HERE, at import time - `archpilot.paths` computes its paths when first
imported, which is before any fixture could run.
"""

from __future__ import annotations

import atexit
import os
import shutil
import tempfile
from pathlib import Path

SANDBOX = Path(tempfile.mkdtemp(prefix="archpilot-tests-"))
atexit.register(shutil.rmtree, SANDBOX, ignore_errors=True)

for _name, _sub in (("HOME", "home"),
                    ("XDG_CONFIG_HOME", "home/.config"),
                    ("XDG_STATE_HOME", "home/.local/state"),
                    ("XDG_CACHE_HOME", "home/.cache"),
                    ("XDG_DATA_HOME", "home/.local/share"),
                    ("XDG_RUNTIME_DIR", "run"),
                    ("CODEX_HOME", "home/.codex")):
    _dir = SANDBOX / _sub
    _dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.environ[_name] = str(_dir)

# A stand-in dotfiles repo at the place ArchPilot expects it. Only the theme
# package is real (read-only use); it is this checkout's, not the installed one.
_REPO = SANDBOX / "home" / ".config" / ".dotfiles" / "blackwall"
(_REPO / "archpilot").mkdir(parents=True)
(_REPO / "theme").symlink_to(Path(__file__).resolve().parent.parent.parent / "theme")

# No live compositor or session bus: a test must not be able to open, focus or
# close a real window, or raise a real notification.
for _name in ("HYPRLAND_INSTANCE_SIGNATURE", "WAYLAND_DISPLAY", "DISPLAY",
              "DBUS_SESSION_BUS_ADDRESS"):
    os.environ.pop(_name, None)
