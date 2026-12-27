"""Reminders, web apps and emoji."""
from datetime import datetime
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

import pytest

loader = SourceFileLoader("bwtools", str(Path(__file__).resolve().parents[2] / "scripts/blackwall-tools"))
T = module_from_spec(spec_from_loader("bwtools", loader))
loader.exec_module(T)
NOW = datetime(2026, 12, 27, 14, 0)          # a Sunday


@pytest.mark.parametrize("text, at, about", [
    ("20m tea", "2026-12-27 14:20", "tea"),
    ("in 1h30m call mum", "2026-12-27 15:30", "call mum"),
    ("15:30 call", "2026-12-27 15:30", "call"),
    ("9:00 early", "2026-12-28 09:00", "early"),
    ("tomorrow 9:15 bank", "2026-12-28 09:15", "bank"),
    ("tomorrow bank", "2026-12-28 09:00", "bank"),
    ("fri 10:00 dentist", "2027-01-01 10:00", "dentist"),
    ("sunday 10:00 run", "2027-01-03 10:00", "run"),
    ("2027-02-01 8:00 rent", "2027-02-01 08:00", "rent"),
])
def test_when(text, at, about):
    got = T.when(text, NOW)
    assert (got[0].strftime("%Y-%m-%d %H:%M"), got[1]) == (at, about)


@pytest.mark.parametrize("text", ["tea", "", "monkey business", "today 9:00 late", "25:99 x", "m tea"])
def test_no_time_is_an_error(text):
    with pytest.raises(ValueError):
        T.when(text, NOW)


def test_the_note_never_enters_a_unit_file(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "UNITS", tmp_path / "u")
    monkeypatch.setattr(T, "STATE", tmp_path / "s")
    done = type("Done", (), {"returncode": 0, "stdout": "", "stderr": ""})
    monkeypatch.setattr(T, "run", lambda *a, **k: done)
    T.remind("20m $(touch x)\nExecStart=/bin/false")
    assert all("touch" not in p.read_text() for p in (tmp_path / "u").iterdir())


@pytest.mark.parametrize("url", ["https://a.com/$(id)", 'https://a.com/" --x', "file:///etc/passwd", "https://a.com/%u", "javascript://x"])
def test_odd_addresses_are_refused(url, monkeypatch):
    monkeypatch.setattr(T, "fetch", lambda *a: pytest.fail("fetched"))
    with pytest.raises(SystemExit):
        T.webapp(url, "x")


def test_app_id():
    assert T.app_id("https://mail.google.com/mail/u/0/") == "chrome-mail.google.com__mail_u_0_-Default"


def test_emoji_have_names():
    names = T.emoji_list()
    assert len(names) > 1000 and any("grinning face" in n for n in names)


def test_a_page_cannot_reach_the_local_network(monkeypatch):
    monkeypatch.setattr(T.socket, "getaddrinfo", lambda h, p, **k: [(2, 1, 6, "", ("127.0.0.1", p))])
    with pytest.raises(OSError, match="not a public address"):
        T.dial("example.org")(("icons.example.org", 80))


def test_redirects_are_checked_too():
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    seen = []

    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_response(302 if self.path == "/go" else 200)
            if self.path == "/go":
                self.send_header("Location", f"http://127.0.0.1:{server.server_port}/private")
            self.end_headers()
            self.wfile.write(b"hello")

        def log_message(self, *a):
            pass
    server = HTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://localhost:{server.server_port}"
    assert T.fetch(f"{base}/page", "localhost") == b"hello"
    with pytest.raises(OSError):
        T.fetch(f"{base}/go", "localhost")
    server.shutdown()
    assert seen == ["/page", "/go"]


@pytest.mark.parametrize("data", [b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"%!PS-Adobe", b"push graphic-context", b""])
def test_only_real_pictures(data):
    assert T.picture(data) == "" and T.save_icon(data, "x") == ""


def test_a_playlist_is_not_a_video():
    assert T.container(b"#EXTM3U\nfile:///") == ""
    assert T.container(b"\0\0\0\x20ftypisom") == "mov"
    assert T.container(b"\x1a\x45\xdf\xa3" + b"\0" * 12) == "matroska"
