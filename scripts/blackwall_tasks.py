"""What there is to do: each with a state, a deadline or none, an alarm or none, and
a checklist whose steps may have deadlines and alarms of their own.

One file, tasks.json. A deadline is a reminder of blackwall-tools (a systemd timer
and a note under reminders/); the task knows the name of its reminder, and the
reminder knows its task, so a card that is answered finds its way back here.
"""
from __future__ import annotations

import fcntl
import json
import os
import time
from contextlib import contextmanager
from datetime import datetime

STATES = {"todo": "To do", "doing": "Doing", "waiting": "Waiting", "done": "Done"}
KEEPS = 7 * 86400           # seconds a finished one can still be seen
FORMAT = "%Y-%m-%d %H:%M:%S"


def new(text: str, at: datetime | None = None, way: dict | None = None, status: str = "todo", steps: list | None = None) -> dict:
    # `day` is for one that belongs to a day but has no time.
    return {"id": f"t{time.time_ns()}", "text": text, "status": status, "day": "", "at": at.strftime(FORMAT) if at else "", "way": way or {}, "timer": "",
            "steps": steps or [], "finished": 0}


def step(text: str, at: datetime | None = None, way: dict | None = None, done: bool = False) -> dict:
    return {"id": f"s{time.time_ns()}", "text": text, "done": done, "at": at.strftime(FORMAT) if at else "", "way": way or {}, "timer": ""}


def due(one: dict) -> datetime | None:
    try:
        return datetime.strptime(one["at"], FORMAT)
    except (KeyError, ValueError, TypeError):
        return None


def over(one: dict) -> bool:
    return one.get("done") or one.get("status") == "done"


def progress(task: dict) -> tuple[int, int]:
    return sum(bool(s["done"]) for s in task["steps"]), len(task["steps"])


class Tasks:
    """The file, and the reminders that belong to it. `tools` is blackwall-tools as a module."""

    def __init__(self, tools):
        self.tools = tools
        self.file = tools.STATE / "tasks.json"

    def read(self) -> list[dict]:
        try:
            found = json.loads(self.file.read_text())
            return found if isinstance(found, list) else []
        except FileNotFoundError:
            return []
        except ValueError:                      # never write over what cannot be read
            self.file.replace(self.file.with_suffix(f".broken-{int(time.time())}"))
            return []

    @contextmanager
    def changing(self, wait: bool = True):
        """The list, to change; written when the block ends well. The window, the card and a terminal may all want it."""
        self.file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.file.with_suffix(".lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            tasks = self.read()
            before = json.dumps(tasks)
            yield tasks
            if json.dumps(tasks) != before:
                fresh = self.file.with_name(f".tasks.{os.getpid()}")
                fresh.write_text(json.dumps(tasks, ensure_ascii=False, indent=1))
                fresh.replace(self.file)

    # ---- reminders
    def arm(self, one: dict, task: dict) -> None:
        """Give it the timer it should have, and only that."""
        if one["timer"]:
            self.tools.drop(one["timer"])
            one["timer"] = ""
        at = due(one)
        if at and at > datetime.now() and not over(one):
            link = {"task": task["id"]} | ({"step": one["id"], "of": task["text"]} if one is not task else {})
            one["timer"] = self.tools.set_reminder(one["text"], one["way"] | link, at)[2]

    def disarm(self, task: dict) -> None:
        for one in (task, *task["steps"]):
            if one["timer"]:
                self.tools.drop(one["timer"])
                one["timer"] = ""

    # ---- what can be done
    def add(self, task: dict) -> dict:
        for one in (task, *task["steps"]):
            self.arm(one, task)
        with self.changing() as tasks:
            tasks[:] = [t for t in tasks if t["id"] != task["id"]] + [task]
        return task

    def change(self, ident: str, act) -> dict | None:
        """`act(task)` changes it; timers follow what has become different."""
        with self.changing() as tasks:
            task = next((t for t in tasks if t["id"] == ident), None)
            if not task:
                return None
            before = {one["id"]: (one["at"], one["text"], one["way"], over(one)) for one in (task, *task["steps"])}
            timers = {one["id"]: one["timer"] for one in task["steps"]}
            act(task)
            left = {one["id"] for one in task["steps"]}
            for gone in set(timers) - left:
                if timers[gone]:
                    self.tools.drop(timers[gone])
            for one in (task, *task["steps"]):
                closed = over(one) or over(task)
                if closed and one["timer"]:
                    self.tools.drop(one["timer"])
                    one["timer"] = ""
                elif not closed and (before.get(one["id"]) != (one["at"], one["text"], one["way"], over(one)) or not one["timer"]):
                    self.arm(one, task)
            return task

    def state(self, ident: str, status: str) -> None:
        def act(task):
            task["status"], task["finished"] = status, time.time() if status == "done" else 0
        self.change(ident, act)

    def tick(self, ident: str, which: str, done: bool | None = None) -> None:
        def act(task):
            for one in task["steps"]:
                if one["id"] == which:
                    one["done"] = not one["done"] if done is None else done
            if task["status"] == "todo" and any(s["done"] for s in task["steps"]):
                task["status"] = "doing"        # it has begun
        self.change(ident, act)

    def remove(self, ident: str) -> dict | None:
        with self.changing() as tasks:
            task = next((t for t in tasks if t["id"] == ident), None)
            if task:
                self.disarm(task)
                tasks.remove(task)
            return task

    # ---- a reminder that was due, and those from elsewhere
    def answered(self, way: dict, later: str = "", by_itself: bool = False) -> None:
        """The card of a deadline was closed: done, or again at `later`."""
        def act(task):
            one = next((s for s in task["steps"] if s["id"] == way.get("step")), None) if way.get("step") else task
            if not one:
                return
            one["timer"] = ""
            if later:
                one["at"] = later
            elif by_itself and (task["steps"] or task["status"] != "todo"):
                pass                            # nobody said that it is done
            elif one is task:
                task["status"], task["finished"] = "done", time.time()
            else:
                one["done"] = True
                task["status"] = "doing" if task["status"] == "todo" else task["status"]
        self.change(way["task"], act)

    def gather(self) -> list[dict]:
        """The list as it is now: reminders set in a terminal join it, old finished ones leave."""
        try:
            return self.tidy()
        except BlockingIOError:         # a change is being made; the next look tidies
            return self.read()

    def tidy(self) -> list[dict]:
        notes = {p.name for p in (self.tools.STATE / "reminders").glob("blackwall-remind-*")}
        now = datetime.now()
        with self.changing(wait=False) as tasks:
            known = {one["timer"] for t in tasks for one in (t, *t["steps"])}
            for name in sorted(notes - known):
                way = self.tools.how(name)
                try:
                    if way.get("task") and time.time() - (self.tools.STATE / "reminders" / name).stat().st_mtime < 60:
                        continue                # just being set by another window
                    at = datetime.strptime(name.split("-")[2], "%Y%m%d%H%M")
                    task = new((self.tools.STATE / "reminders" / name).read_text(), at, way)
                except (OSError, ValueError, IndexError):
                    continue
                self.tools.link(name, {k: v for k, v in way.items() if k not in ("step", "of")} | {"task": task["id"]})
                tasks.append(task | {"timer": name})
            for task in list(tasks):
                for one in (task, *task["steps"]):
                    if not one["timer"] or one["timer"] in notes:
                        continue
                    one["timer"] = ""           # it was due, or it was dropped in a terminal
                    if (due(one) or now) > now:
                        one["at"] = ""
                        if one is task and not task["steps"] and task["status"] == "todo":
                            tasks.remove(task)
                if task not in tasks:
                    continue
                if task["status"] == "done" and time.time() - task["finished"] > KEEPS:
                    tasks.remove(task)
            return list(tasks)
