"""What the field under the picker understands."""
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "settings"), str(ROOT / "settings/tests")]
gi = pytest.importorskip("gi")
gi.require_version("Gtk", "4.0")
from blackwall_settings.timepick import read  # noqa: E402
from test_reminder_cards import tools  # noqa: E402, F401

NOW = datetime(2026, 12, 28, 12, 0)
LATER = date(2026, 12, 30)


@pytest.mark.parametrize("words, hour, minute", [("14:30", 14, 30), ("1430", 14, 30), ("930", 9, 30), ("9", 9, 0), ("9.05", 9, 5), ("00:00", 0, 0)])
def test_numbers_are_a_time_on_the_chosen_day(tools, words, hour, minute):  # noqa: F811
    assert read(words, LATER, False, tools, NOW) == datetime(2026, 12, 30, hour, minute)


def test_a_time_that_is_over_today_means_tomorrow(tools):  # noqa: F811
    assert read("9", NOW.date(), False, tools, NOW) == datetime(2026, 12, 29, 9, 0)
    assert read("9", NOW.date(), True, tools, NOW) == datetime(2026, 12, 28, 9, 0)      # the day is fixed: it stays, and shows as over


def test_words_name_their_own_day(tools):  # noqa: F811
    assert read("20m", LATER, False, tools, NOW) == NOW + timedelta(minutes=20)
    assert read("20m", LATER, True, tools, NOW) is None


@pytest.mark.parametrize("words", ["25:00", "12:75", "soonish"])
def test_nonsense_is_no_time(tools, words):  # noqa: F811
    assert read(words, LATER, False, tools, NOW) is None
