"""blackwall-pins adds folders to file dialogs and never drops a pin."""
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "blackwall-pins"


def test_adds_once_and_keeps_what_is_there(tmp_path):
    (tmp_path / "dev").mkdir()
    (tmp_path / "Pictures/Screenshots").mkdir(parents=True)
    conf = tmp_path / ".config"
    (conf / "gtk-3.0").mkdir(parents=True)
    (conf / "gtk-3.0/bookmarks").write_text("file:///mine Mine\n")
    (conf / "QtProject.conf").write_text("[FileDialog]\nshortcuts=file:, file:///mine\nviewMode=Detail\n")
    env = {"HOME": str(tmp_path), "PATH": os.environ["PATH"]}
    for expected in ("2 for GTK, 2 for KDE, 2 for Qt", "0 for GTK, 0 for KDE, 0 for Qt"):
        out = subprocess.run([SCRIPT], env=env, capture_output=True, text=True, check=True).stdout
        assert expected in out
    lines = (conf / "gtk-3.0/bookmarks").read_text().splitlines()
    assert lines == ["file:///mine Mine", f"file://{tmp_path}/dev Projects",
                     f"file://{tmp_path}/Pictures/Screenshots Screenshots"]
    text = (conf / "QtProject.conf").read_text()
    assert "file:///mine, file://" in text and "viewMode=Detail" in text
