"""The bar's workspace pills: what shows, and the last refresh after a burst."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "blackwall-bar-workspaces"
loader = importlib.machinery.SourceFileLoader("bar_workspaces", str(SCRIPT))
bar = importlib.util.module_from_spec(importlib.util.spec_from_loader("bar_workspaces", loader))
loader.exec_module(bar)


def test_pills():
    state = {"active": 1, "open": [1, 4], "windows": {"1": 0, "4": 2}}
    assert json.loads(bar.pill(1, state))["class"] == ["ws", "active", "empty"]
    assert json.loads(bar.pill(4, state))["class"] == ["ws", "occupied"]
    assert json.loads(bar.pill(3, state)) == {"text": ""}


def test_a_burst_ends_with_one_more_refresh(monkeypatch, tmp_path):
    class Socket:
        chunks = [b"closewindow>>a\n", b"destroyworkspacev2>>4,4\n", None, b""]

        def connect(self, path): pass
        def close(self): pass
        def recv(self, _): return self.chunks.pop(0)

    class Stop(Exception):
        pass

    def ready(r, w, x, timeout):
        if Socket.chunks[0] is None:
            assert timeout == bar.SETTLE
            Socket.chunks.pop(0)
            return [], [], []
        return r, [], []

    def sleep(_):
        raise Stop

    seen = []
    monkeypatch.setattr(bar.socket, "socket", lambda *_: Socket())
    monkeypatch.setattr(bar.select, "select", ready)
    monkeypatch.setattr(bar, "signature", lambda: "x")
    monkeypatch.setattr(bar, "refresh", lambda: seen.append(1))
    monkeypatch.setattr(bar.time, "sleep", sleep)
    try:
        bar.cmd_listen()
    except Stop:
        pass
    assert len(seen) == 5      # start, connect, two events, settled
