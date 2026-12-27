"""Tasks: every deadline has its reminder, and only while it is needed."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "settings/tests")]
import blackwall_tasks as tasks  # noqa: E402
from test_reminder_cards import tools  # noqa: E402, F401

SOON = datetime.now().replace(microsecond=0) + timedelta(hours=2)


@pytest.fixture
def book(tools):  # noqa: F811
    return tasks.Tasks(tools)


def set_ones(book):
    return {p.name: p.read_text() for p in (book.tools.STATE / "reminders").glob("*")}


def trip(book):
    return book.add(tasks.new("trip", SOON, {"alarm": True}, steps=[tasks.step("bag", SOON - timedelta(hours=1), {"stay": False}), tasks.step("keys")]))


def test_a_timer_for_each_deadline_with_its_own_way(book):
    task = trip(book)
    assert sorted(set_ones(book).values()) == ["bag", "trip"]
    assert book.tools.how(task["timer"]) == {"alarm": True, "task": task["id"]}
    assert book.tools.how(task["steps"][0]["timer"]) == {"stay": False, "task": task["id"], "step": task["steps"][0]["id"], "of": "trip"}
    assert book.read()[0]["steps"][1]["timer"] == ""


def test_what_is_done_does_not_ring_and_rings_again_when_undone(book):
    task = trip(book)
    book.tick(task["id"], task["steps"][0]["id"])
    assert list(set_ones(book).values()) == ["trip"] and book.read()[0]["status"] == "doing"
    book.state(task["id"], "done")
    assert not set_ones(book)
    book.state(task["id"], "waiting")
    assert list(set_ones(book).values()) == ["trip"]


def test_only_a_changed_line_gets_a_new_timer(book):
    task = trip(book)
    before = task["steps"][0]["timer"]
    book.change(task["id"], lambda t: t.update(text="long trip"))
    now = book.read()[0]
    assert now["steps"][0]["timer"] == before and now["timer"] != task["timer"] and len(set_ones(book)) == 2
    book.change(task["id"], lambda t: t["steps"].pop(0))
    assert list(set_ones(book).values()) == ["long trip"]


def test_removed_and_put_back(book):
    task = trip(book)
    gone = book.remove(task["id"])
    assert not set_ones(book) and not book.read()
    book.add(gone)
    assert len(set_ones(book)) == 2


def test_the_answer_of_a_card_comes_back(book):
    task = trip(book)
    way = book.tools.how(task["steps"][0]["timer"])
    book.tools.drop(task["steps"][0]["timer"])
    later = (datetime.now() + timedelta(minutes=10)).strftime(tasks.FORMAT)
    book.answered(way, later)
    step = book.read()[0]["steps"][0]
    assert step["at"] == later and step["timer"] in set_ones(book)
    book.answered(way)
    assert book.read()[0]["steps"][0]["done"] and book.read()[0]["status"] == "doing"
    book.answered(book.tools.how(task["timer"]), by_itself=True)
    assert book.read()[0]["status"] == "doing", "a card that went away by itself says nothing about a checklist"


def test_reminders_from_a_terminal_join_and_leave(book):
    _at, _about, name = book.tools.set_reminder("3h tea")
    (task,) = book.gather()
    assert (task["text"], task["timer"]) == ("tea", name) and book.tools.how(name)["task"] == task["id"]
    assert len(book.gather()) == 1
    book.tools.drop(name)
    assert book.gather() == []


def test_a_task_without_a_time_stays_and_old_finished_ones_go(book):
    book.add(tasks.new("someday"))
    done = book.add(tasks.new("old"))
    book.state(done["id"], "done")
    assert len(book.gather()) == 2
    book.change(done["id"], lambda t: t.update(finished=1))
    assert [t["text"] for t in book.gather()] == ["someday"]


def test_a_broken_file_is_kept(book):
    book.file.parent.mkdir(parents=True, exist_ok=True)
    book.file.write_text("{oops")
    book.add(tasks.new("x"))
    assert len(book.read()) == 1 and len(list(book.file.parent.glob("tasks.broken-*"))) == 1
