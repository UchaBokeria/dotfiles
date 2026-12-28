"""How a page moves under a wheel and under fingers."""
import sys
from pathlib import Path

import pytest

pytest.importorskip("gi")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from blackwall_settings.kit import Way
except (ImportError, ValueError):
    pytest.skip("GTK 4 is not here", allow_module_level=True)

FRAME = 1 / 120


def play(way, at, seconds, low=0.0, high=5000.0):
    seen = [at]
    for _ in range(int(seconds / FRAME)):
        place = way.step(at, low, high, FRAME)
        if place is None:
            break
        at = place
        seen.append(at)
    return seen


def swipe(way, at, now, by=10.0, many=20):
    for _ in range(many):
        way.fingers(at, by, now)
        at = way.step(at, 0.0, 5000.0, FRAME) or at
        now += FRAME
    return at, now


def test_a_notch_of_the_wheel_arrives_exactly_without_turning_back():
    way = Way()
    way.wheel(100.0, 110.0)
    seen = play(way, 100.0, 2)
    assert seen[-1] == 210.0 and seen == sorted(seen)
    assert max(b - a for a, b in zip(seen, seen[1:])) < 20


def test_fingers_run_on_and_slow_down():
    way = Way()
    at, now = swipe(way, 0.0, 10.0)
    way.leave(at, now)
    seen = play(way, at, 4)
    assert 300 < seen[-1] - at < 700
    steps = [b - a for a, b in zip(seen, seen[1:])]
    assert all(b <= a + 0.5 for a, b in zip(steps[:-1], steps[1:-1]))
    assert way.goal is None


def test_fingers_that_rested_leave_the_page_where_it_is():
    way = Way()
    at, now = swipe(way, 0.0, 10.0)
    way.leave(at, now + 0.3)
    assert abs(play(way, at, 2)[-1] - 200) < 1


def test_it_stops_at_the_end_and_a_touch_catches_it():
    way = Way()
    at, now = swipe(way, 4900.0, 10.0)
    assert at <= 5000
    way.leave(at, now)
    assert play(way, at, 4)[-1] == 5000.0 and way.goal is None
    way = Way()
    at, now = swipe(way, 0.0, 10.0)
    way.leave(at, now)
    at = play(way, at, 0.1)[-1]
    way.fingers(at, 1.0, now + 0.1)
    assert abs(play(way, at, 1)[-1] - at - 1) < 0.5


def test_a_page_that_somebody_else_moves_is_let_go():
    way = Way()
    way.wheel(0.0, 500.0)
    way.step(0.0, 0.0, 5000.0, FRAME)
    assert way.step(3000.0, 0.0, 5000.0, FRAME) is None and way.goal is None
