"""The clock of the evening colours, with a stand-in for the filter and the time."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/blackwall-night"


class Night(unittest.TestCase):
    def run_at(self, now, start, end):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            state = tmp / ".local/state/blackwall"
            state.mkdir(parents=True)
            (state / "settings.json").write_text(json.dumps({"night": {"from": start, "to": end}}))
            bins = tmp / "bin"
            bins.mkdir()
            for name, body in {"date": f"echo {now}", "pgrep": f"test -e {tmp}/on", "pkill": f"unlink {tmp}/on",
                               "hyprsunset": f"echo $2 > {tmp}/on", "sleep": ":",
                               "hyprctl": f"if [ -n \"$3\" ]; then echo $3 > {tmp}/on; else cat {tmp}/on; fi", "eww": ":", "notify-send": ":"}.items():
                (bins / name).write_text(f"#!/bin/sh\n{body}\n")
                (bins / name).chmod(0o755)
            subprocess.run([SCRIPT, "auto"], env={**os.environ, "HOME": str(tmp), "PATH": f"{bins}:{os.environ['PATH']}"},
                           stderr=subprocess.DEVNULL, timeout=10)
            return (tmp / "on").read_text().strip() if (tmp / "on").exists() else ""

    def test_across_midnight(self):
        for now, want in {"20:59": "", "21:00": "4300", "23:59": "4300", "00:00": "4300", "06:59": "4300", "07:00": ""}.items():
            self.assertEqual(self.run_at(now, "21:00", "07:00"), want, now)

    def test_within_a_day(self):
        for now, want in {"08:59": "", "09:00": "4300", "16:59": "4300", "17:00": ""}.items():
            self.assertEqual(self.run_at(now, "09:00", "17:00"), want, now)


if __name__ == "__main__":
    unittest.main()
