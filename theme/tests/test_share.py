"""blackwall-share against a made-up Syncthing."""
import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "blackwall-share"


@pytest.fixture
def share(monkeypatch, tmp_path):
    loader = importlib.machinery.SourceFileLoader("blackwall_share", str(SCRIPT))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("blackwall_share", loader))
    loader.exec_module(module)
    module.CONFIG = tmp_path / "config.xml"
    module.CONFIG.write_text("<configuration/>")
    module.sent = []
    module.folder = {"paused": False, "type": "sendreceive"}
    module.db = {"state": "idle", "needTotalItems": 0}
    module.peers = {"a": {"connected": False}, "b": {"connected": True}}

    def api(path, change=None):
        if change:
            module.sent.append((path, change))
        return (module.folder if path.startswith("config") else module.db if path.startswith("db")
                else {"connections": module.peers})
    monkeypatch.setattr(module, "api", api)
    monkeypatch.setattr(module, "refresh", lambda: None)
    return module


def test_one_peer_online_is_enough(share):
    assert share.sync_status() == {"present": True, "mode": "both", "connected": True, "text": "up to date"}


@pytest.mark.parametrize("kind,mode", [("sendonly", "send"), ("receiveonly", "receive")])
def test_one_way_is_reported(share, kind, mode):
    share.folder["type"] = kind
    assert share.sync_status()["mode"] == mode


def test_full_disk_is_not_called_up_to_date(share):
    share.db = {"state": "error", "needTotalItems": 0, "error": "insufficient space"}
    assert share.sync_status()["text"].startswith("error")


def test_paused_is_off(share):
    share.folder["paused"] = True
    assert share.sync_status()["mode"] == "off"


def test_nobody_online(share):
    share.peers = {"a": {"connected": False}}
    assert share.sync_status()["text"] == "waiting for the others"


@pytest.mark.parametrize("word,change", [
    ("off", {"paused": True}),
    ("send", {"paused": False, "type": "sendonly"}),
    ("both", {"paused": False, "type": "sendreceive"}),
])
def test_switching(share, word, change):
    assert share.main(["sync", word]) == 0
    assert share.sent == [("config/folders/downloadsync-shared", change)]


def test_unknown_words_change_nothing(share):
    assert share.main(["sync", "everything"]) == 2
    assert share.sent == []
