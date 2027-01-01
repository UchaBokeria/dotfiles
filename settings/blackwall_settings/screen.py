"""The screen a person is working on: the one Hyprland calls focused. It follows the pointer, so a click on a bar is on it."""
import json
import os
import socket

from gi.repository import Gdk


def active() -> Gdk.Monitor:
    screens = list(Gdk.Display.get_default().get_monitors())
    if len(screens) > 1:
        try:
            with socket.socket(socket.AF_UNIX) as line:
                line.settimeout(0.5)
                line.connect(f"{os.environ['XDG_RUNTIME_DIR']}/hypr/{os.environ['HYPRLAND_INSTANCE_SIGNATURE']}/.socket.sock")
                line.sendall(b"j/monitors")
                said = b""
                while piece := line.recv(8192):
                    said += piece
            name = next(m["name"] for m in json.loads(said) if m["focused"])
            return next(s for s in screens if s.get_connector() == name)
        except (OSError, KeyError, ValueError, StopIteration):
            pass
    return screens[0]
