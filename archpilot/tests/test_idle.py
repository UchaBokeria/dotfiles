"""An idle `claude` child is stopped; nothing else is."""

from __future__ import annotations

import asyncio

from archpilot import config
from archpilot.engine.claude_code import ClaudeCodeEngine

from test_codex import harness  # noqa: F401  (fixture)


class Child:
    def __init__(self, busy=False):
        self.has_children = busy
        self.stopped = False

    async def stop(self):
        self.stopped = True


def prepare(daemon, minutes):
    daemon.cfg = config.Config(config._merge(
        daemon.cfg.data, {"session": {"idle_stop_minutes": minutes}}))
    daemon._turn_lock = asyncio.Lock()
    daemon._idle_timers = {}
    return daemon.manager.new(mode="ask", model="haiku")


def run(daemon, session, seconds=0.05):
    async def go():
        daemon._arm_idle_stop(session)
        await asyncio.sleep(seconds)
    asyncio.run(go())


def test_an_idle_child_is_stopped(harness):
    session = prepare(harness, 0.0001)
    session.engine = child = Child()
    run(harness, session)
    assert child.stopped and session.engine is None


def test_a_child_with_work_of_its_own_is_left_running(harness):
    session = prepare(harness, 0.0001)
    session.engine = child = Child(busy=True)
    run(harness, session)
    assert not child.stopped and session.engine is child


def test_zero_minutes_keeps_the_child(harness):
    session = prepare(harness, 0)
    session.engine = child = Child()
    run(harness, session)
    assert not child.stopped and harness._idle_timers == {}


def test_a_new_turn_disarms_the_timer(harness):
    session = prepare(harness, 0.0005)
    session.engine = child = Child()

    async def go():
        harness._arm_idle_stop(session)
        harness._disarm_idle_stop(session)
        await asyncio.sleep(0.08)

    asyncio.run(go())
    assert not child.stopped


def test_the_engine_notices_its_own_children(tmp_path):
    async def go():
        engine = ClaudeCodeEngine(["sh", "-c", "sleep 1 & echo up; wait"], tmp_path)
        lone = ClaudeCodeEngine(["sleep", "1"], tmp_path)
        await engine.start()
        await lone.start()
        await engine._proc.stdout.readline()
        seen = engine.has_children, lone.has_children
        engine._proc.kill()
        lone._proc.kill()
        return seen

    assert asyncio.run(go()) == (True, False)
