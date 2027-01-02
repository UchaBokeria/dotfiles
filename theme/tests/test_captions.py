"""The two lines of the live captions."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("captions", str(Path(__file__).resolve().parents[2] / "scripts/blackwall-captions"))
captions = importlib.util.module_from_spec(importlib.util.spec_from_loader("captions", loader))
loader.exec_module(captions)


def say(*events):
    text = captions.Text()
    for at, kind, words in events:
        text.take({"type": kind, "text": words}, at)
    return text.shown()


def test_sure_and_unsure_words_are_told_apart():
    assert say((9, "open", "How are")) == ("", "", "How are")
    assert say((9, "final", "How are you?"), (9.5, "open", "Fine I")) == ("", "How are you? ", "Fine I")


def test_lines_do_not_move_when_words_come():
    words = ("word " * 40).split()
    seen = [captions.wrap(" ".join(words[:n])) for n in range(1, 41)]
    for less, more in zip(seen, seen[1:]):
        assert more[:len(less) - 1] == less[:-1] and more[len(less) - 1].startswith(less[-1])
    assert all(len(line) <= captions.WIDE for line in seen[-1])


def test_after_silence_it_begins_anew():
    assert say((1, "final", "Old."), (9, "open", "New"))[1:] == ("", "New")
    assert say((1, "final", "Old."), (2, "pause", ""), (2.5, "final", "New."))[1:] == ("New.", "")


def test_a_long_open_part_reaches_into_the_line_above():
    above, sure, unsure = say((1, "open", "word " * 20))
    assert above and not sure and unsure
