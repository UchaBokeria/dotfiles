"""Filesystem locations ArchPilot uses. Single source of truth."""

from __future__ import annotations

import os
import re
from pathlib import Path

HOME = Path.home()

#: The dotfiles repo. Edits under here are git-tracked, therefore revertable,
#: which is what makes "confirm irreversible only" a defensible default.
DOTFILES = HOME / ".config" / ".dotfiles" / "blackwall"

#: Default cwd for ArchPilot sessions. Chosen so every conversation is
#: resumable from one predictable place with `claude --resume <uuid>`.
BASE_DIR = DOTFILES / "archpilot"

#: Where the Claude Code CLI keeps its session transcripts.
CLAUDE_PROJECTS = HOME / ".claude" / "projects"

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "archpilot"
CONFIG_FILE = CONFIG_DIR / "config.toml"


def runtime_dir() -> Path:
    """Per-user runtime dir, falling back to /tmp when XDG_RUNTIME_DIR is unset.

    H7: the /tmp fallback used to mkdir under the default umask (0755) with a
    predictable name — any local user could traverse it and squat the socket
    path. Now 0700 + owned-by-us check, matching what PAM guarantees for the
    real runtime dir.
    """
    base = os.environ.get("XDG_RUNTIME_DIR")
    if base:
        path = Path(base)
        path.mkdir(parents=True, exist_ok=True)
        return path
    path = Path(f"/tmp/archpilot-{os.getuid()}")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        if path.stat().st_uid != os.getuid():
            raise RuntimeError(f"{path} is not owned by this user; refusing")
        path.chmod(0o700)
    except OSError as exc:
        raise RuntimeError(f"insecure runtime dir {path}: {exc}")
    return path


def state_dir() -> Path:
    """Persistent state. Unlike the runtime dir, this survives a reboot."""
    base = os.environ.get("XDG_STATE_HOME", HOME / ".local" / "state")
    path = Path(base) / "archpilot"
    path.mkdir(parents=True, exist_ok=True)
    return path


def last_session_file() -> Path:
    return state_dir() / "last-session.json"


def shim_dir() -> Path:
    """Directory prepended to the claude child's PATH.

    Holds a `sudo` wrapper that adds -A, so sudo asks our askpass helper
    instead of a tty that does not exist. A shim is used rather than rewriting
    the command in the hook because a rewritten command makes the transcript
    lie about what ran - and the model notices and flags it as tampering.
    """
    path = runtime_dir() / "archpilot-bin"
    path.mkdir(parents=True, exist_ok=True)
    return path


def socket_path() -> Path:
    return runtime_dir() / "archpilot.sock"


def shot_dir() -> Path:
    path = runtime_dir() / "archpilot-shots"
    path.mkdir(parents=True, exist_ok=True)
    return path


def claude_project_dir(cwd: Path) -> Path:
    """Mirror the CLI's cwd -> project-dir slug so we can find transcripts.

    The CLI slugifies an absolute path by replacing every character that is not
    a letter or digit with "-", which leaves a leading "-" and doubles up on
    the "." in ".dotfiles" -> "--".
    Verified against the real directory names under ~/.claude/projects.
    """
    return CLAUDE_PROJECTS / re.sub(r"[^A-Za-z0-9]", "-", str(cwd.resolve()))
