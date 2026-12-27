"""blackwall-glass keep: rebuild when an update made it necessary, and only then."""
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "scripts/blackwall-glass"
PACKAGES = "hyprland 0.57.2-4\naquamarine 0.16.0-1"


def tool(folder, name, body):
    path = folder / name
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(0o755)


@pytest.fixture
def machine(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    so = tmp_path / ".local/share/blackwall/hyprglass/hyprglass.so"
    so.parent.mkdir(parents=True)
    so.write_text("plugin")
    tool(bin_, "pacman", f"if [ $# = 2 ]; then echo hyprland 0.57.2-4; else printf '{PACKAGES}\\n'; fi")
    tool(bin_, "ldd", "echo fine")
    tool(bin_, "hyprctl", "echo")
    tool(bin_, "notify-send", "exit 0")
    # the first thing a rebuild does is fetch; stop there and leave a mark
    tool(bin_, "git", f"touch {tmp_path}/rebuilding; exit 1")
    tool(bin_, "sleep", "exit 0")

    def run():
        env = {**os.environ, "HOME": str(tmp_path), "PATH": f"{bin_}:{os.environ['PATH']}",
               "XDG_RUNTIME_DIR": str(tmp_path)}
        subprocess.run([str(SCRIPT), "keep"], env=env, capture_output=True, timeout=20)
        return (tmp_path / "rebuilding").exists()

    run.bin, run.stamp = bin_, Path(f"{so}.built-for")
    return run


def test_first_run_only_remembers(machine):
    assert not machine()
    assert machine.stamp.read_text().strip() == PACKAGES


def test_same_packages_need_nothing(machine):
    machine.stamp.write_text(PACKAGES + "\n")
    assert not machine()


def test_an_updated_library_means_a_rebuild(machine):
    machine.stamp.write_text(PACKAGES.replace("0.16.0-1", "0.15.1-1") + "\n")
    assert machine()


def test_an_unlisted_hyprland_builds_nothing_by_itself(machine):
    tool(machine.bin, "pacman", "echo hyprland 9.9.9-1")
    machine.stamp.write_text("old\n")
    assert not machine()


def test_a_missing_library_means_a_rebuild(machine):
    tool(machine.bin, "ldd", "echo 'libaquamarine.so.13 => not found'")
    assert machine()


def test_a_paused_plugin_means_a_rebuild(machine):
    tool(machine.bin, "hyprctl",
         "printf 'Plugin hyprglass by Hyprnux:\\n\\tHandle: 1\\n\\tVersion: 1\\n\\tDescription: Paused (hyprland_version): x\\n'")
    assert machine()
