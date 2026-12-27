"""Behaviour of Claude Code 2.1.358, recorded from small live runs."""

from __future__ import annotations

import asyncio
import re
import sys
import time

import pytest

from archpilot import modes, paths, problems
from archpilot.engine.claude_code import ClaudeCodeEngine
from archpilot.session import Session, SessionManager

from test_codex import harness  # noqa: F401  (fixture)
from test_engine import drain, engine_with, line


def make(**kw):
    return Session.create(mode=kw.pop("mode", "ask"), model="haiku", **kw)


# -- a finished background task answers on its own ------------------------------

def test_a_background_task_report_does_not_answer_the_next_prompt():
    """The CLI runs a turn of its own when a background task ends. Nobody is
    reading then, so it is first in the pipe at the next prompt."""
    events = drain(engine_with([
        line({"type": "assistant", "message": {"content": [
            {"type": "text", "text": "The background command finished."}]}}),
        line({"type": "result", "result": "The background command finished.",
              "origin": {"kind": "task-notification"}}),
        line({"type": "result", "result": "banana"}),
    ]))
    assert [e.text for e in events if e.kind == "result"][0] == "banana"
    kinds = [e.kind for e in events]
    assert kinds.index("reset") > kinds.index("message"), "stale text is withdrawn"


# -- a child that dies must say why ---------------------------------------------

def test_a_child_that_exits_early_is_reported(tmp_path):
    script = ("import os,sys,time; os.close(1); time.sleep(0.2);"
              "print('Error: boom', file=sys.stderr); sys.exit(1)")

    async def go():
        engine = ClaudeCodeEngine([sys.executable, "-c", script], tmp_path)
        await engine.start()
        try:
            return [e async for e in engine.events()]
        finally:
            await engine.stop()

    events = asyncio.run(go())
    assert [(e.kind, e.text) for e in events] == [("error", "Error: boom")]


# -- context meter --------------------------------------------------------------

def _assistant(cache_read, parent=None, model="claude-haiku-5-5"):
    return line({"type": "assistant", "parent_tool_use_id": parent, "message": {
        "model": model, "content": [{"type": "text", "text": "x"}],
        "usage": {"input_tokens": 2, "cache_creation_input_tokens": 100,
                  "cache_read_input_tokens": cache_read}}})


def test_context_is_the_last_request_not_the_sum_of_the_turn():
    """result.usage adds up every API call of the turn."""
    events = drain(engine_with([
        _assistant(11000),
        _assistant(18000),
        _assistant(500000, parent="toolu_1", model="claude-sonnet-5-6"),
        line({"type": "result", "result": "ok",
              "usage": {"input_tokens": 4, "cache_read_input_tokens": 29000},
              "modelUsage": {"claude-sonnet-5-6": {"contextWindow": 200000},
                             "claude-haiku-5-5": {"contextWindow": 1000000}}}),
    ]))
    session = make()
    session.record_usage(events[-1].raw)
    assert session.context_used == 18102
    assert session.context_total == 1000000, "the window of the model answering"


# -- rate limits ----------------------------------------------------------------

def _limit(kind, used=None, ahead=270000):
    resets = int(time.time()) + ahead
    info = {"status": "allowed", "rateLimitType": kind, "resetsAt": resets}
    if used is not None:
        info["unifiedWindows"] = {kind: {"utilization": used, "resetsAt": resets,
                                         "status": "allowed"}}
    return {"rate_limit_info": info}


def test_seven_day_windows_reach_the_weekly_meters():
    session = make()
    session.record_limits(_limit("seven_day", used=0.32))
    session.record_limits(_limit("seven_day_opus", used=0.9))
    snap = session.snapshot()
    assert snap["limit_week"] and snap["limit_week_pct"] == 68
    assert snap["limit_week_opus_pct"] == 10


def test_every_reported_window_is_read_not_only_the_binding_one():
    info = _limit("five_hour", used=0.5, ahead=3600)["rate_limit_info"]
    info["unifiedWindows"]["seven_day"] = {"utilization": 0.25,
                                           "resetsAt": int(time.time()) + 90000}
    session = make()
    session.record_limits({"rate_limit_info": info})
    snap = session.snapshot()
    assert snap["limit_5h_pct"] == 50 and snap["limit_week_pct"] == 75


def test_a_window_that_rolled_over_is_full_again():
    session = make()
    session.record_limits(_limit("five_hour", used=0.9, ahead=-5))
    assert session.snapshot()["limit_5h_pct"] == 100


# -- transcripts and resuming ---------------------------------------------------

def test_project_slug_matches_the_cli(tmp_path):
    """Seen on disk: every character that is not a letter or digit is "-"."""
    cwd = tmp_path / "Slug_dir with space.v1+x"
    assert paths.claude_project_dir(cwd).name == re.sub(
        r"[^A-Za-z0-9]", "-", str(cwd.resolve()))


def test_a_transcript_filed_under_another_slug_is_still_found(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "CLAUDE_PROJECTS", tmp_path)
    session = make()
    filed = tmp_path / "-shortened-by-the-cli-abc123" / f"{session.id}.jsonl"
    filed.parent.mkdir()
    filed.write_text("{}\n")
    assert session.transcript == filed


@pytest.mark.parametrize("exists,flag", [(True, "--resume"), (False, "--session-id")])
def test_resume_follows_the_transcript(tmp_path, monkeypatch, exists, flag):
    """--session-id on an existing transcript exits "already in use", so a
    crashed child broke every later prompt; --resume without one also fails."""
    monkeypatch.setattr(paths, "CLAUDE_PROJECTS", tmp_path)
    seen = []

    async def start(self):
        seen.append(self._argv)

    monkeypatch.setattr(ClaudeCodeEngine, "start", start)
    manager = SessionManager({"ask": tmp_path / "ask.json"})
    session = manager.new(mode="ask", model="haiku")
    session.restored = not exists       # the flag alone must not decide
    if exists:
        session.transcript.parent.mkdir(parents=True)
        session.transcript.write_text("{}\n")
    asyncio.run(manager.ensure_started(session))
    assert flag in seen[0]


# -- failure messages -----------------------------------------------------------

def test_an_unknown_model_is_named_as_such():
    problem = problems.from_result({
        "subtype": "success", "is_error": True, "api_error_status": 404,
        "result": "There's an issue with the selected model (claude-nope). It may "
                  "not exist or you may not have access to it."})
    assert problem.kind == problems.MODEL


def test_an_error_list_is_shown_instead_of_no_detail():
    problem = problems.from_result({
        "subtype": "error_during_execution", "is_error": True,
        "errors": ["No conversation found with session ID: abc"]})
    assert "No conversation found" in problem.detail
# -- effort ---------------------------------------------------------------------

def test_claude_is_never_handed_an_effort_it_would_ignore(tmp_path):
    argv = modes.build_argv(mode="ask", session_id="s", model="opus",
                            effort="ultra", settings_file=tmp_path / "s.json")
    assert argv[argv.index("--effort") + 1] == "max"


def test_the_effort_chip_skips_ultra_on_claude(harness):
    session = harness.manager.new(mode="ask", model="haiku", effort="max")
    assert asyncio.run(harness.apply_setting("effort", None, True)) == "low"
    assert asyncio.run(harness.apply_setting("effort", "ultra", False)) is None
    assert session.effort == "low"


def test_switching_engine_clamps_effort_and_clears_the_meters(harness):
    session = harness.manager.new(mode="ask", model="gpt-a", engine_name="codex",
                                  effort="ultra")
    session.context_used, session.context_total = 9000, 258400
    session.limits = {"weekly": int(time.time()) + 100}

    asyncio.run(harness.apply_setting("engine", "claude", False))
    assert session.effort == "max"
    snap = session.snapshot()
    assert snap["context_total"] == "" and snap["limit_week"] == ""
