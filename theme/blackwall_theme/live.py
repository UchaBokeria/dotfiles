"""Colours that follow the wallpaper in a window that is already open.

A GTK window reads its style once. `follow` gives it that style and gives it a
new one whenever the palette file changes, so no window keeps yesterday's
colours until somebody closes it.
"""

from __future__ import annotations

from typing import Callable

from .palette import HANDOFF, load
from .tokens import build


def follow(css: Callable[[object], str], changed: Callable[[object], None] | None = None):
    """Style this program's windows with css(tokens), now and after each change.

    Returns what has to stay referenced for as long as the windows live.
    """
    from gi.repository import Gdk, Gio, GLib, Gtk

    provider = Gtk.CssProvider()
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    waiting = [0]

    def apply() -> bool:
        waiting[0] = 0
        try:
            tokens = build(load())
        except Exception:  # noqa: BLE001 - half a file; the next event brings the rest
            return False
        provider.load_from_string(css(tokens))
        if changed:
            changed(tokens)
        return False

    def noticed(*_event) -> None:
        # One change arrives as several events, the first while the file is empty.
        if waiting[0]:
            GLib.source_remove(waiting[0])
        waiting[0] = GLib.timeout_add(150, apply)

    apply()
    # The folder, not the file: a file that gets replaced takes its watch along.
    HANDOFF.parent.mkdir(parents=True, exist_ok=True)
    watch = Gio.File.new_for_path(str(HANDOFF.parent)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
    watch.connect("changed", lambda _m, one, other, _e: noticed() if HANDOFF.name in (
        one.get_basename(), other.get_basename() if other else "") else None)
    return provider, watch
