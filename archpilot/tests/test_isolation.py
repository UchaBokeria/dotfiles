"""The suite must never touch the real user's files."""

from __future__ import annotations

import os
import pwd
from pathlib import Path

from archpilot import config, paths

REAL_HOME = Path(pwd.getpwuid(os.getuid()).pw_dir)


def test_every_user_location_is_redirected():
    for location in (paths.HOME, paths.CONFIG_FILE, paths.CLAUDE_PROJECTS,
                     paths.state_dir(), paths.runtime_dir()):
        assert not location.is_relative_to(REAL_HOME), location
        assert not location.is_relative_to(f"/run/user/{os.getuid()}"), location


def test_saving_config_stays_in_the_sandbox():
    assert config.save(config.load())
    assert paths.CONFIG_FILE.exists()
    assert not paths.CONFIG_FILE.is_relative_to(REAL_HOME)
