"""Drive the local AI, one `ai-turn` process per turn.

`~/ai` is the laptop's own model behind one door; `ai-turn` there answers one
message and tells about it in JSON lines (see its header). The conversation is
kept on that side under this session's id, and shows up in Open WebUI and in
the `ai` command as well, so a chat can be picked up anywhere.

Safety: its tools have their own modes (ask looks, accept asks before every
command, bypass asks only before deleting). A question comes back as a
`confirm` line and is answered by the same approval panel as Claude's.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
from collections import deque
from pathlib import Path
from typing import AsyncIterator, Awaitable, Callable

from .claude_code import STDERR_TAIL, STREAM_LIMIT, EngineEvent

HOME = Path.home() / "ai"
TALKS = Path(os.environ.get("AI_CHATS_STATE") or Path.home() / ".local/state/ai") / "talks"

#: ai's name for a model -> the one its choice.json remembers.
MODELS = {"qwen4": "official", "qwen4-uncensored": "uncensored"}
_PICTURE = re.compile(r"^- (/.+\.(?:png|jpe?g|webp))$", re.I | re.M)


def binary() -> Path:
    return HOME / "bin" / "ai-turn"


def available() -> bool:
    return binary().is_file()


def recent_model() -> str:
    """The model used last, wherever that was: the terminal, Open WebUI or here."""
    try:
        chosen = json.loads((HOME / "choice.json").read_text()).get("model")
    except (OSError, ValueError, AttributeError):
        chosen = None
    return next((name for name, known in MODELS.items() if known == chosen), "qwen4")


def talk_file(key: str) -> Path:
    return TALKS / f"{key}.json"


class LocalEngine:
    """Same surface as the other engines: start, send, events, cancel, stop."""

    def __init__(self, *, cwd: Path, key: str, mode: str, model: str,
                 effort: str = "low", preamble: str = "",
                 extra_env: dict[str, str] | None = None,
                 confirm: Callable[[str, str], Awaitable[bool]] | None = None,
                 command: tuple[str, ...] = ()):
        self._cwd = cwd
        self._asked = {"key": key, "mode": mode, "model": model,
                       "effort": effort, "preamble": preamble}
        self._confirm = confirm
        self._command = command or (str(binary()),)
        self._attached = False
        self._proc: asyncio.subprocess.Process | None = None
        self._stderr: deque[str] = deque(maxlen=STDERR_TAIL)
        self._drain: asyncio.Task | None = None
        #: The question as it was typed, without what the desktop added to it.
        self.typed = ""
        #: Earlier turns another engine answered; told once.
        self.seed: list = []
        #: For one turn: a media model and its files, instead of an answer.
        self.make: tuple[str, list] | None = None

    @property
    def stderr_tail(self) -> str:
        return "\n".join(self._stderr)

    @property
    def running(self) -> bool:
        return self._attached

    async def start(self) -> None:
        if not Path(self._command[0]).exists():
            raise RuntimeError("the local AI is not set up here: ~/ai/bin/ai-turn is missing")
        self._attached = True

    async def send(self, text: str) -> None:
        if not self._attached:
            raise RuntimeError("engine is not running")
        await self._end()
        self._stderr.clear()
        proc = await asyncio.create_subprocess_exec(
            *self._command, cwd=str(self._cwd), limit=STREAM_LIMIT,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE)
        self._proc = proc
        self._drain = asyncio.create_task(self._read_stderr(proc))
        seed = [{"prompt": t["prompt"], "answer": t["answer"]} for t in self.seed]
        self._say({**self._asked, "text": text, "typed": self.typed or text,
                   "seed": seed, "images": _PICTURE.findall(text),
                   **({"make": self.make[0], "files": self.make[1]} if self.make else {})})
        self.seed, self.make = [], None

    def _say(self, what: dict) -> None:
        if self._proc is not None and self._proc.stdin is not None:
            self._proc.stdin.write((json.dumps(what, ensure_ascii=False) + "\n").encode())

    async def _read_stderr(self, proc) -> None:
        with contextlib.suppress(ValueError, asyncio.LimitOverrunError):
            while line := await proc.stderr.readline():
                if text := line.decode("utf-8", "replace").rstrip():
                    self._stderr.append(text)

    async def events(self) -> AsyncIterator[EngineEvent]:
        proc = self._proc
        if proc is None or proc.stdout is None:
            raise RuntimeError("engine is not running")
        while line := await proc.stdout.readline():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            kind, text = event.get("t"), str(event.get("text") or "")
            if kind == "delta":
                yield EngineEvent("delta", text, event)
            elif kind in ("status", "tool"):
                if text:
                    yield EngineEvent("tool", text[:1].lower() + text[1:], event)
            elif kind == "confirm":
                allowed = await self._confirm(str(event.get("command") or ""),
                                              str(event.get("why") or "")) if self._confirm else False
                self._say({"answer": allowed})
            elif kind == "error":
                yield EngineEvent("error", text, event)
                return
            elif kind == "result":
                yield EngineEvent("result", text, {
                    "usage": {"input_tokens": int(event.get("used") or 0)},
                    "modelUsage": {"local": {"contextWindow": int(event.get("room") or 0)}}})
                return
        await asyncio.sleep(0)
        if not self._attached:
            return              # stopped by the user: what it said so far stays
        yield EngineEvent("error", self.stderr_tail or "the local AI stopped without an answer", {})

    async def _end(self, grace: float = 2.0) -> None:
        proc, self._proc = self._proc, None
        if proc is None:
            return
        if proc.returncode is None:
            try:
                await asyncio.wait_for(proc.wait(), grace)
            except asyncio.TimeoutError:
                with contextlib.suppress(ProcessLookupError):
                    proc.terminate()
                try:
                    await asyncio.wait_for(proc.wait(), 1)
                except asyncio.TimeoutError:
                    with contextlib.suppress(ProcessLookupError):
                        proc.kill()
                    await proc.wait()
        if self._drain is not None:
            self._drain.cancel()

    async def cancel(self) -> None:
        self._attached = False
        await self._end(grace=0)

    async def stop(self) -> None:
        self._attached = False
        await self._end()
