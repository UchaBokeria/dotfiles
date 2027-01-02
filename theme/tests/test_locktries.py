"""What the lock screen says about wrong passwords, with made-up records."""
import os
import subprocess
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/blackwall-locktries"


def said(tmp, *ago, conf="", howdy=True, valid="V", ask=()):
    now = int(time.time())
    rows = "".join(f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now - a))} TTY   /dev/tty1   {valid}\n" for a in ago)
    (tmp / "records").write_text("me:\nWhen                Type  Source    Valid\n" + rows)
    (tmp / "faillock").write_text(f"#!/bin/sh\ncat {tmp}/records\n")
    (tmp / "faillock").chmod(0o755)
    (tmp / "tally").write_text("x" if ago else "")
    (tmp / "conf").write_text(conf)
    (tmp / "pam").write_text("auth sufficient pam_howdy.so\n" if howdy else "")
    env = dict(os.environ, BLACKWALL_FAILLOCK=str(tmp / "faillock"), BLACKWALL_FAILLOCK_TALLY=str(tmp / "tally"),
               BLACKWALL_FAILLOCK_CONF=str(tmp / "conf"), BLACKWALL_LOCK_PAM=str(tmp / "pam"))
    return subprocess.run([SCRIPT, *ask], env=env, capture_output=True, text=True, check=True).stdout


def test_quiet_when_nothing_is_wrong(tmp_path):
    assert said(tmp_path) == ""
    assert said(tmp_path, 5, valid="I") == ""


def test_counts_the_tries_left(tmp_path):
    assert "2 tries left, then 10 minutes" in said(tmp_path, 5)
    assert "One try left" in said(tmp_path, 30, 5)
    assert "4 tries left, then 2 minutes" in said(tmp_path, 5, conf="# deny = 9\ndeny = 5\nunlock_time = 120\n")


def test_old_ones_do_not_count(tmp_path):
    assert "2 tries left" in said(tmp_path, 2000, 5)
    assert said(tmp_path, 2000) == ""


@pytest.mark.parametrize("howdy", [True, False])
def test_counts_down_while_closed(tmp_path, howdy):
    assert said(tmp_path, 60, 30, 20, ask=["time"]).strip() in ("9:40", "9:39")
    assert said(tmp_path, 30, 20, ask=["time"]) == ""
    words = said(tmp_path, 60, 30, 20, howdy=howdy)
    assert ("Your face still works" in words) is howdy
    assert said(tmp_path, 700, 650, 601) == ""
