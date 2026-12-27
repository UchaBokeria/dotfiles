"""What the Recorder does with sound, without a window: taking it, looking at it, changing it."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
from array import array
from datetime import datetime
from pathlib import Path

RATE, CHANNELS = 48000, 2
STEP = RATE // 20 * CHANNELS * 2        # bytes of a twentieth of a second
SOURCES = {"mic": ["@DEFAULT_SOURCE@"], "computer": ["@DEFAULT_MONITOR@"], "both": ["@DEFAULT_SOURCE@", "@DEFAULT_MONITOR@"]}
KINDS = {"mp3": ["-c:a", "libmp3lame", "-q:a", "2"], "m4a": ["-c:a", "aac", "-b:a", "192k"], "opus": ["-c:a", "libopus", "-b:a", "96k"],
         "wav": ["-c:a", "pcm_s16le"], "flac": ["-c:a", "flac"]}
#: Changes to a whole recording: name, filter.
CHANGES = {
    "clean": "highpass=f=80,afftdn=nr=20:nf=-40:tn=1",
    "level": "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000",
    "pauses": "silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=-1:stop_duration=0.7:stop_threshold=-45dB",
}
FF = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]


def home() -> Path:
    told = subprocess.run(["xdg-user-dir", "MUSIC"], capture_output=True, text=True).stdout.strip() if shutil.which("xdg-user-dir") else ""
    # Without a music folder xdg-user-dir answers with the home folder itself.
    base = Path(told) if told and Path(told) != Path.home() else Path.home() / "Music"
    return Path(os.environ.get("BLACKWALL_RECORDINGS", base / "Recordings"))


def loudest(raw: bytes) -> float:
    """0 to 1, of one piece of sound."""
    part = array("h", raw[:len(raw) // 2 * 2])
    return max(max(part), -min(part)) / 32768 if part else 0.0


def clock(seconds: float, tenths: bool = False) -> str:
    whole = int(seconds)
    text = f"{whole // 3600}:{whole // 60 % 60:02}:{whole % 60:02}" if whole >= 3600 else f"{whole // 60:02}:{whole % 60:02}"
    return f"{text}.{int(seconds * 10) % 10}" if tenths else text


def free_name(folder: Path, name: str, kind: str = ".flac") -> Path:
    name = re.sub(r"[/\x00-\x1f]", " ", name).strip().lstrip(".")[:120] or "Recording"
    path, count = folder / f"{name}{kind}", 2
    while path.exists():
        path, count = folder / f"{name} {count}{kind}", count + 1
    return path


class Take:
    """One recording being made. The raw sound goes to the disk as it comes, so nothing is lost if the program ends."""

    def __init__(self, source: str, folder: Path, heard):
        folder.mkdir(parents=True, exist_ok=True)
        self.folder, self.heard = folder, heard
        self.raw = folder / f".{datetime.now():%Y-%m-%d %H.%M.%S}.pcm"
        self.paused, self.written, self.marks, self.error = False, 0, [], ""
        inputs = [w for name in SOURCES[source] for w in ("-f", "pulse", "-fragment_size", str(STEP), "-i", name)]
        mix = ["-filter_complex", "amix=inputs=2:normalize=0,alimiter=limit=0.97"] if len(SOURCES[source]) > 1 else []
        self.program = subprocess.Popen([*FF, *inputs, *mix, "-ac", str(CHANNELS), "-ar", str(RATE), "-f", "s16le", "-flush_packets", "1", "-"],
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.thread = threading.Thread(target=self.listen, daemon=True)
        self.thread.start()

    @property
    def seconds(self) -> float:
        return self.written / (RATE * CHANNELS * 2)

    def listen(self) -> None:
        with open(self.raw, "wb", buffering=0) as out:
            while piece := self.program.stdout.read(STEP):
                if not self.paused:
                    out.write(piece)
                    self.written += len(piece)
                self.heard(loudest(piece))
        if not self.written:
            self.error = self.program.stderr.read().decode(errors="replace").strip()[-200:] or "No sound came"

    def mark(self) -> None:
        self.marks.append(round(self.seconds, 2))

    def stop(self) -> Path | None:
        self.program.terminate()
        self.thread.join(4)
        if self.thread.is_alive():
            self.program.kill()
            self.thread.join(2)
        path = keep(self.raw)
        if path and self.marks:
            marks_set(path, self.marks)
        return path


def keep(raw: Path) -> Path | None:
    """Raw sound becomes a file any program plays."""
    if raw.stat().st_size < STEP:
        raw.unlink()
        return None
    out = free_name(raw.parent, f"Recording {raw.name[1:-4]}")
    done = subprocess.run([*FF, "-f", "s16le", "-ar", str(RATE), "-ac", str(CHANNELS), "-i", str(raw), "-c:a", "flac", str(out)], capture_output=True)
    if done.returncode or not out.exists():
        out.unlink(missing_ok=True)
        return None                     # the raw sound stays, and is tried again at the next start
    raw.unlink()
    return out


def rescue(folder: Path) -> list[Path]:
    """Recordings a crash left behind. One that still grows belongs to another window."""
    return [p for raw in folder.glob(".*.pcm") if time.time() - raw.stat().st_mtime > 5 and (p := keep(raw))]


def all_of(folder: Path) -> list[Path]:
    found = [p for p in folder.iterdir() if p.suffix[1:] in KINDS and not p.name.startswith(".")] if folder.is_dir() else []
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)


def length(path: Path) -> float:
    told = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        return float(told.stdout)
    except ValueError:
        return 0.0


def shape(path: Path, bars: int = 400) -> list[float]:
    """The loudest moment of each of `bars` equal parts."""
    raw = subprocess.run([*FF, "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True).stdout
    size = max(2, len(raw) // 2 // bars * 2)
    return [loudest(raw[i:i + size]) for i in range(0, len(raw) - size + 1, size)][:bars]


def between(a: float, b: float, cut: bool) -> str:
    if cut:
        return f"aselect='not(between(t,{a:.3f},{b:.3f}))',asetpts=N/SR/TB"
    return f"atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS"


def change(path: Path, how: str) -> str:
    """Runs a filter over a recording and keeps the one before for `undo`. Gives what went wrong, or nothing."""
    old = path.parent / ".before"
    old.mkdir(exist_ok=True)
    new = path.with_name(f".new-{path.name}")
    done = subprocess.run([*FF, "-i", str(path), "-af", how, *KINDS[path.suffix[1:]], str(new)], capture_output=True, text=True)
    if done.returncode or not new.exists() or length(new) < 0.05:
        new.unlink(missing_ok=True)
        return done.stderr.strip()[-160:] or "Nothing would be left"
    when = path.stat().st_mtime
    shutil.copy2(path, old / path.name)
    os.utime(new, (when, when))         # its place in the list stays
    new.replace(path)
    return ""


def undo(path: Path) -> bool:
    before = path.parent / ".before" / path.name
    if not before.exists():
        return False
    before.replace(path)
    return True


def forget_old(folder: Path, days: int = 30) -> None:
    for old in (folder / ".before").glob("*"):
        if time.time() - old.stat().st_ctime > days * 86400:
            old.unlink()


def copy_as(path: Path, kind: str) -> Path | None:
    out = free_name(path.parent, path.stem, f".{kind}")
    done = subprocess.run([*FF, "-i", str(path), *KINDS[kind], str(out)], capture_output=True)
    return out if not done.returncode else None


def _marks(folder: Path) -> dict:
    try:
        return json.loads((folder / ".marks.json").read_text())
    except (OSError, ValueError):
        return {}


def marks(path: Path) -> list[float]:
    return _marks(path.parent).get(path.name, [])


def marks_set(path: Path, spots: list[float], was: str = "") -> None:
    kept = _marks(path.parent)
    kept.pop(was or path.name, None)
    if spots:
        kept[path.name] = sorted(spots)
    new = path.parent / ".marks.new"
    new.write_text(json.dumps(kept))
    new.replace(path.parent / ".marks.json")


def rename(path: Path, name: str) -> Path:
    if name.strip() == path.stem or not name.strip():
        return path
    out, spots = free_name(path.parent, name, path.suffix), marks(path)
    path.rename(out)
    before = path.parent / ".before" / path.name
    if before.exists():
        before.rename(before.with_name(out.name))
    if spots:
        marks_set(out, spots, was=path.name)
    return out
