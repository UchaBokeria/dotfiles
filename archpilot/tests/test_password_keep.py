"""A remembered sudo password: memory only, and only for approved commands."""
import asyncio

import pytest

from archpilot import daemon as daemon_mod
from archpilot import ipc


class Writer:
    def __init__(self):
        self.sent = []

    def write(self, data):
        self.sent.append(ipc.decode(data))

    async def drain(self):
        pass


@pytest.fixture
def daemon(monkeypatch):
    monkeypatch.setattr(daemon_mod, "_ui_open", lambda: None)
    d = daemon_mod.Daemon()

    async def quiet(*_):
        pass
    monkeypatch.setattr(d, "broadcast", quiet)
    monkeypatch.setattr(d, "push_state", quiet)
    d._sudo_armed = True
    return d


async def ask(d, sudo, typed=None, keep="once"):
    writer = Writer()
    task = asyncio.create_task(d.ask_password({"prompt": "p", "sudo": sudo}, writer))
    for _ in range(3):
        await asyncio.sleep(0)
    prompted = d._password is not None
    if prompted:
        d.submit_password(typed or "", keep)
    await task
    return writer.sent[-1]["password"], prompted


def test_once_is_not_kept(daemon):
    async def go():
        assert await ask(daemon, 1, "pw") == ("pw", True)
        assert daemon._kept is None
        assert (await ask(daemon, 2, "pw"))[1]
    asyncio.run(go())


def test_kept_answers_the_next_command_but_not_a_refusal(daemon):
    async def go():
        await ask(daemon, 1, "pw", "15m")
        assert await ask(daemon, 2) == ("pw", False)
        # The same sudo asking twice was refused: forget it and ask the user.
        assert await ask(daemon, 2, "new") == ("new", True)
        assert daemon._kept is None
    asyncio.run(go())


def test_kept_runs_out_and_needs_an_approval(daemon, monkeypatch):
    async def go():
        await ask(daemon, 1, "pw", "15m")
        daemon._sudo_armed = False
        assert await ask(daemon, 2) == ("", False)
        daemon._sudo_armed = True
        later = daemon_mod.time.monotonic() + 901
        monkeypatch.setattr(daemon_mod.time, "monotonic", lambda: later)
        assert (await ask(daemon, 3, "again"))[1]
    asyncio.run(go())


def test_it_never_reaches_the_state(daemon):
    async def go():
        await ask(daemon, 1, "hunter2-secret", "restart")
        assert "hunter2-secret" not in repr(daemon.snapshot())
    asyncio.run(go())
