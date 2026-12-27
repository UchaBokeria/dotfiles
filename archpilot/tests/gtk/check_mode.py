#!/usr/bin/env python3
"""A click on Ask or Act names that mode, whatever the window last heard.

Run:  python3 tests/gtk/check_mode.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from archpilot import ipc
from archpilot.ui.gtk_app import ArchPilotWindow

for known in ("ask", "action", None):
    for wanted in ("ask", "action"):
        sent = []
        window = ArchPilotWindow.__new__(ArchPilotWindow)
        window.state = {"mode": known}
        window._send = sent.append
        ArchPilotWindow._pick_mode(window, wanted)
        assert sent == [{"op": ipc.OP_SET, "field": "mode", "value": wanted}], (known, wanted, sent)
print("6 passed, 0 failed")
