"""What the pages offer, from answers that are given here."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "settings"), str(ROOT / "theme")]


def test_the_vpn_page_offers_what_the_panel_does(monkeypatch):
    from blackwall_settings import pages as P
    told = []
    monkeypatch.setattr(P.store, "script", lambda *a, **_k: told.append(a))
    f = {"vpn": {"ts": {"present": True, "profiles": [{"id": "a", "label": "One", "sub": "", "active": True}, {"id": "b", "label": "Two", "sub": "x", "active": False}],
                        "exits": [{"name": "box", "ip": "100.1.1.1", "online": False, "active": True}]},
                 "wg": {"tunnels": [{"name": "wg0", "up": False, "address": "", "online": 0, "peers": []}]}, "forti": {"present": True}}}
    groups = dict(P.net_groups(f))
    rows = list(groups["Tailscale accounts"][0].options(f))
    assert [r[0] for r in rows] == ["One", "Two"] and not rows[0][2]
    rows[1][2][0][1]()
    way = groups["Way out to the internet"][0]
    assert way.get(f) == "100.1.1.1"
    way.set("none")
    assert told == [("vpn", "ts-switch", "b"), ("vpn", "ts-exit", "none")]
    assert [r[0] for r in groups["Other tunnels"][0].options(f)] == ["wg0", "Fortinet"]
    assert P.net_groups({}) == []          # drawn before the answers are there
