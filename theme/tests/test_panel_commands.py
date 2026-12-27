"""A click in a panel runs a shell command. Names from outside must not become part of it."""
import json
import re
import shlex
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Checked where they are made: a zone comes from the system's own list.
ROW = " :{}:80:WPA2:AA\\:BB\\:CC\\:DD\\:EE\\:FF:2412 MHz:1"      # as `nmcli -t` writes it
SAFE = {"zone.tz", "index"}


def test_no_panel_puts_quotes_around_a_value_itself():
    """'${entry.ssid}' ends at the first quote in the name; scripts give `arg`, already quoted."""
    wrong = []
    for file in (ROOT / "eww").rglob("*.yuck"):
        for number, line in enumerate(file.read_text().splitlines(), 1):
            if "background-image" in line or line.lstrip().startswith(";;"):
                continue
            for name in re.findall(r"(?<!=)'\$\{([^}]*)\}'", line):
                if name not in SAFE:
                    wrong.append(f"{file.relative_to(ROOT)}:{number} {name}")
    assert not wrong, wrong


def test_a_hostile_network_name_stays_one_word(tmp_path):
    evil = "x'; touch HACKED; echo '"
    fake = tmp_path / "nmcli"
    fake.write_text(f"#!/bin/sh\ncase \"$*\" in *connection*) ;; *) printf '%s\\n' {shlex.quote(ROW.format(evil))};; esac\n")
    fake.chmod(0o755)
    out = subprocess.run(["/usr/bin/python3", ROOT / "scripts/blackwall-wifi.py"], capture_output=True, text=True,
                         env={"PATH": f"{tmp_path}:/usr/bin"}, check=True).stdout
    one = json.loads(out)[0]
    assert one["ssid"] == evil
    ran = subprocess.run(["sh", "-c", f"printf %s {one['arg']}"], capture_output=True, text=True, cwd=tmp_path)
    assert ran.stdout == evil and not (tmp_path / "HACKED").exists()


def test_every_list_with_outside_names_gives_the_quoted_form():
    for script in ("blackwall-wifi.py", "blackwall-notify", "blackwall-quiet", "blackwall-audio-devices.py", "blackwall-power"):
        assert '"arg": shlex.quote(' in (ROOT / "scripts" / script).read_text(), script
