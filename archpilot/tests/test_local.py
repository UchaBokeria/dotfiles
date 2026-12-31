"""The local AI as an engine: its program is a stand-in here."""
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from archpilot import daemon as daemon_mod
from archpilot import ipc, modes, policy
from archpilot.context import local as local_ctx
from archpilot.context import relevance, screen, window
from archpilot.engine import local

KEY = "11111111-1111-1111-1111-111111111111"


def program(tmp_path, body):
    path = tmp_path / "ai-turn"
    path.write_text(f"#!{sys.executable}\nimport json, sys, time\nasked = json.loads(sys.stdin.readline())\n"
                    "def tell(**e): print(json.dumps(e), flush=True)\n" + body)
    path.chmod(0o755)
    return (str(path),)


def turn(engine, text, **more):
    async def run():
        await engine.start()
        for name, value in more.items():
            setattr(engine, name, value)
        await engine.send(text)
        out = [e async for e in engine.events()]
        await engine.stop()
        return out
    return asyncio.run(run())


def engine(tmp_path, body, **more):
    return local.LocalEngine(cwd=tmp_path, key=KEY, mode="ask", model="qwen4", command=program(tmp_path, body), **more)


def test_a_turn_from_start_to_end(tmp_path):
    got = turn(engine(tmp_path, """
tell(t="status", text="Loading Qwen4"); tell(t="delta", text="a"); tell(t="delta", text="b")
tell(t="result", text="ab", used=700, room=65536)"""), "hi")
    assert [(e.kind, e.text) for e in got] == [("tool", "loading Qwen4"), ("delta", "a"), ("delta", "b"), ("result", "ab")]
    assert got[-1].raw["usage"]["input_tokens"] == 700


def test_it_is_told_the_typed_words_the_old_turns_and_the_pictures(tmp_path):
    body = 'open(sys.argv[0] + ".in", "w").write(json.dumps(asked)); tell(t="result", text="x")'
    turn(engine(tmp_path, body), "<archpilot-context>\n</archpilot-context>\n\nhi\n\n- /run/a b.png\n- /etc/fstab",
         typed="hi", seed=[{"prompt": "p", "answer": "a", "took": 1}])
    asked = json.loads((tmp_path / "ai-turn.in").read_text())
    assert asked["typed"] == "hi" and asked["images"] == ["/run/a b.png"]
    assert asked["seed"] == [{"prompt": "p", "answer": "a"}] and asked["key"] == KEY


@pytest.mark.parametrize("answer", [True, False])
def test_a_question_goes_through_us(tmp_path, answer):
    seen = []

    async def confirm(command, why):
        seen.append((command, why))
        return answer
    got = turn(engine(tmp_path, """
tell(t="confirm", command="rm x", why="w"); tell(t="result", text=str(json.loads(sys.stdin.readline())["answer"]))""",
                      confirm=confirm), "hi")
    assert seen == [("rm x", "w")] and got[-1].text == str(answer)


def test_a_program_that_dies_is_an_error(tmp_path):
    got = turn(engine(tmp_path, 'print("no model", file=sys.stderr); sys.exit(3)'), "hi")
    assert got[-1].kind == "error"


def test_stopping_is_not_an_error(tmp_path):
    async def run():
        one = engine(tmp_path, 'tell(t="delta", text="half"); time.sleep(30)')
        await one.start()
        await one.send("hi")
        out = []
        async for event in one.events():
            out.append(event.kind)
            await one.cancel()
        return out
    assert asyncio.run(asyncio.wait_for(run(), 10)) == ["delta"]


# ---- which model

@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(local, "HOME", tmp_path / "ai")
    monkeypatch.setattr(local, "TALKS", tmp_path / "talks")
    (tmp_path / "ai/bin").mkdir(parents=True)
    (tmp_path / "ai/bin/ai-turn").write_text("")
    (tmp_path / "talks").mkdir()
    return tmp_path


def choose(home, model):
    (home / "ai/choice.json").write_text(json.dumps({"engine": "llama", "model": model}))


@pytest.fixture
def daemon(home, monkeypatch):
    monkeypatch.setattr(daemon_mod.persist, "save", lambda *a, **k: None)
    monkeypatch.setattr(daemon_mod.persist, "load_all", lambda: [])
    monkeypatch.setattr(daemon_mod.config, "save", lambda *a: True)
    one = daemon_mod.Daemon()
    one.cfg.data["engine"]["default"] = "local"
    return one


def test_the_model_used_last_elsewhere_is_the_usual_one(home, daemon):
    choose(home, "uncensored")
    assert daemon.snapshot()["model"] == "qwen4-uncensored"
    session = daemon.manager.new(mode="ask", model="qwen4-uncensored", engine_name="local")
    choose(home, "official")
    assert daemon.snapshot()["model"] == "qwen4"            # an open chat follows too
    asyncio.run(daemon.apply_setting("model", "qwen4-uncensored", False))
    assert daemon.snapshot()["model"] == "qwen4-uncensored" and session.picked


def test_effort_fits_the_local_scale(home, daemon):
    assert daemon.snapshot()["effort"] == "low"             # config says medium
    assert daemon._fit_effort("local", "ultra") == "max" and daemon._fit_effort("claude", "off") == "low"


def test_without_the_local_ai_the_engine_is_not_offered(home, daemon):
    assert "local" in daemon._engines()
    (home / "ai/bin/ai-turn").unlink()
    assert "local" not in daemon._engines()


def test_a_switch_to_local_brings_the_old_turns(home, daemon):
    choose(home, "official")
    session = daemon.manager.new(mode="ask", model="haiku", engine_name="claude")
    session.turns = [{"prompt": "p", "answer": "a", "engine": "claude"}]
    asyncio.run(daemon.apply_setting("engine", "local", False))
    assert session.pending_turns == session.turns and session.model == "qwen4"


# ---- chats

def test_chats_kept_here_come_back(home):
    local.talk_file(KEY).write_text(json.dumps({"id": "w1", "at": 5, "messages": [
        {"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:"}}, {"type": "text", "text": "what is it"}]},
        {"role": "assistant", "content": "a cat"}]}))
    assert [(t["prompt"], t["answer"]) for t in local_ctx.turns(KEY)] == [("what is it", "a cat")]
    assert [(e.prompt, e.session_id) for e in local_ctx.recent()] == [("what is it", KEY)]
    assert local_ctx.turns("../" + KEY) == []


def test_open_webui_chats_without_those_already_here(home):
    local.talk_file(KEY).write_text(json.dumps({"id": "w1", "messages": []}))
    tool = home / "ai/bin/ai-turn"
    tool.write_text("#!/bin/sh\necho '[{\"id\":\"w1\",\"title\":\"a\",\"at\":1},{\"id\":\"w2\",\"title\":\"b\",\"at\":2}]'")
    tool.chmod(0o755)
    assert [e.session_id for e in local_ctx.webui()] == ["webui:w2"]


# ---- bypass

@pytest.mark.parametrize("command", ["rm -r x", "sudo rm x", "git clean -fd", "git reset --hard", "find . -delete",
                                     "docker volume rm a", "sudo pacman -Rns vim", "python -c 'os.remove(1)'", "git -C /x clean -fd",
                                     "git --no-pager -c a=b reset --hard", "git branch -d x", "sudo pacman --noconfirm -R vim", "pacman --remove vim"])
def test_deleting_still_asks(command):
    assert policy.deletes(command)


@pytest.mark.parametrize("command", ["ls", "sudo systemctl restart x", "cp a b", "git commit -m 'form'", "echo farm", "sudo pacman -S vim"])
def test_the_rest_does_not(command):
    assert not policy.deletes(command)


@pytest.mark.parametrize("command", ["git " + "-c " * 3000 + "x", "git " + "-c -a " * 3000, "git " + "--a=b " * 3000,
                                     "pacman " + "-a " * 3000 + "x", "git push " + "--forc " * 3000, "rm" * 9000])
def test_judging_never_takes_long(command):
    began = time.monotonic()
    policy.deletes(command)
    assert time.monotonic() - began < 1


def test_a_hook_that_cannot_decide_in_time_refuses(tmp_path):
    hook = Path(__file__).resolve().parent.parent / "hooks/pretooluse.py"
    slow = (f"import sys, runpy, time; sys.argv = ['x', '--mode', 'bypass']; sys.path.insert(0, {str(hook.parent.parent / 'src')!r})\n"
            "import archpilot.policy as p; p.classify = lambda *a: time.sleep(30)\n"
            f"import signal; real = signal.alarm; signal.alarm = lambda s: real(1 if s else 0)\nrunpy.run_path({str(hook)!r}, run_name='__main__')")
    done = subprocess.run([sys.executable, "-c", slow], input='{"tool_name": "Bash", "tool_input": {"command": "x"}}', capture_output=True, text=True, timeout=10)
    assert done.returncode == 2 and not done.stdout, done.stderr


def test_the_cycle_has_bypass_next_to_ask():
    assert modes.MODES == ("ask", "bypass", "action")


class Writer:
    def __init__(self):
        self.said = b""

    def write(self, data):
        self.said += data

    async def drain(self):
        pass


def test_auto_is_believed_only_while_a_bypass_chat_runs(home, daemon, monkeypatch):
    async def no(meta):
        return "deny"
    monkeypatch.setattr(daemon, "_wait_for_answer", no)
    session = daemon.manager.new(mode="ask", model="haiku")
    asked = {"op": ipc.OP_ASK_PERMISSION, "tool_input": {"command": "sudo true"}, "auto": True}

    def answer():
        writer = Writer()
        asyncio.run(daemon.ask_permission(asked, writer))
        return json.loads(writer.said)["decision"]
    session.status = "thinking"
    assert answer() == "deny"
    session.mode = "bypass"
    assert answer() == "allow" and daemon._sudo_armed
    session.status = "idle"
    assert answer() == "deny"


# ---- the screen

@pytest.mark.parametrize("text", ["what is on my screen", "this window looks off", "why is the bar on screen twice", "can you see it",
                                  "how does it look", "what am i looking at", "რა არის ეკრანზე", "the current desktop"])
def test_talk_about_the_screen(text):
    assert screen.wanted(text)


@pytest.mark.parametrize("text", ["how much ram is free", "write a for loop in fish", "which key takes a screenshot", "change the waybar clock",
                                  "how do I take a screenshot"])
def test_other_talk(text):
    assert not screen.wanted(text)


def test_only_the_exact_look_command_is_allowed():
    for command, want in (("archpilot look", "allow"), ("archpilot look window", "allow"), ("archpilot look; rm x", "ask"),
                          ("/tmp/archpilot look", "ask"), ("archpilot run 0", "ask")):
        assert policy.classify("Bash", {"command": command}, "/tmp")[0].value == want, command


def test_translate_this_takes_the_selection():
    assert "selection" in relevance.wanted_for("translate this")
    assert "selection" in relevance.wanted_for("please translate it to Georgian")
    assert "selection" not in relevance.wanted_for("translate this sentence: good morning")


@pytest.mark.parametrize("message, looks", [
    ({"text": "what is on my screen"}, True), ({"text": "Translate: my screen broke", "quoted": True}, False),
    ({"text": "what is on my screen", "attachments": ["/a.PNG"]}, False), ({"text": "is my screen in this list", "attachments": ["/a.txt"]}, True)])
def test_only_own_words_without_a_picture_look(home, daemon, monkeypatch, message, looks):
    seen = []

    async def turn_(session, text, explicit=None, look=True):
        seen.append(look)
    monkeypatch.setattr(daemon, "run_turn", turn_)

    async def go():
        await daemon._on_prompt(message)
        await asyncio.sleep(0)
    asyncio.run(go())
    assert seen == [looks]


def test_the_window_behind_ours_is_the_one_meant(monkeypatch):
    monkeypatch.setattr(window, "_hyprctl", lambda *a: {"class": "dev.archpilot.ui", "title": "ArchPilot"})
    monkeypatch.setattr(screen, "_windows", lambda: [
        {"class": "dev.archpilot.ui", "focusHistoryID": 0}, {"class": "firefox", "focusHistoryID": 2, "title": "b"},
        {"class": "kitty", "focusHistoryID": 1, "title": "a"}])
    assert window.active().cls == "kitty"
