import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from blackwall_settings import sound

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


@pytest.fixture
def tone(tmp_path):
    out = tmp_path / "Tone.flac"
    subprocess.run([*sound.FF, "-f", "lavfi", "-i", "sine=440:duration=4", "-af", "volume='if(between(t,1,2),0,1)':eval=frame", str(out)], check=True)
    return out


def test_cutting_keeping_and_going_back(tone):
    assert sound.length(tone) == pytest.approx(4, abs=.05)
    assert sound.change(tone, sound.between(1, 2, cut=True)) == "" and sound.length(tone) == pytest.approx(3, abs=.05)
    assert sound.undo(tone) and sound.length(tone) == pytest.approx(4, abs=.05) and not sound.undo(tone)
    assert sound.change(tone, sound.between(.5, 1, cut=False)) == "" and sound.length(tone) == pytest.approx(.5, abs=.05)


def test_a_change_that_leaves_nothing_changes_nothing(tone):
    before = tone.read_bytes()
    assert sound.change(tone, sound.between(9, 10, cut=False)) and tone.read_bytes() == before


@pytest.mark.parametrize("name", sound.CHANGES)
def test_every_change_works(tone, name):
    assert sound.change(tone, sound.CHANGES[name]) == ""


def test_the_quiet_second_is_seen(tone):
    bars = sound.shape(tone, 40)
    assert len(bars) == 40 and max(bars[12:18]) < .01 < min(bars[2:8])


def test_what_a_crash_left_is_kept(tmp_path):
    raw = tmp_path / ".2026-12-27 10.00.00.pcm"
    raw.write_bytes(b"\x00\x10" * sound.RATE * 2)
    assert sound.rescue(tmp_path) == []             # still being written, for all we know
    import os
    os.utime(raw, (0, 0))
    assert [p.name for p in sound.rescue(tmp_path)] == ["Recording 2026-12-27 10.00.00.flac"] and not raw.exists()


def test_names_stay_in_the_folder_and_marks_follow(tone):
    sound.marks_set(tone, [2.0, 1.0])
    new = sound.rename(tone, "../../a/b")
    assert new.parent == tone.parent and new.exists() and sound.marks(new) == [1.0, 2.0] and sound.marks(tone) == []
    assert sound.copy_as(new, "mp3").suffix == ".mp3" and sound.clock(3725.4, True) == "1:02:05.4"
