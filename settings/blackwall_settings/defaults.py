"""Which program opens what: the browser, mail, pictures and so on."""
from __future__ import annotations

#: key: (title, glyph, the types that follow the choice; the first one is asked)
KINDS = {
    "browser": ("Browser", "\U000f059f", ("x-scheme-handler/https", "x-scheme-handler/http", "text/html", "application/xhtml+xml",
                "x-scheme-handler/about", "x-scheme-handler/unknown", "x-scheme-handler/chrome", "application/x-extension-htm",
                "application/x-extension-html", "application/x-extension-shtml", "application/x-extension-xht", "application/x-extension-xhtml")),
    "mail": ("Mail", "\U000f01ee", ("x-scheme-handler/mailto",)),
    "files": ("Files", "\U000f024b", ("inode/directory",)),
    "text": ("Text and code", "\U000f0219", ("text/plain", "text/markdown", "text/x-log", "application/json", "application/x-shellscript", "text/x-python")),
    "pdf": ("PDF", "\U000f0226", ("application/pdf",)),
    "pictures": ("Pictures", "\U000f02e9", ("image/png", "image/jpeg", "image/gif", "image/webp", "image/bmp", "image/tiff", "image/avif", "image/svg+xml")),
    "video": ("Video", "\U000f0567", ("video/mp4", "video/x-matroska", "video/webm", "video/quicktime", "video/x-msvideo", "video/mpeg", "video/ogg")),
    "music": ("Music", "\U000f075a", ("audio/mpeg", "audio/flac", "audio/mp4", "audio/ogg", "audio/x-wav", "audio/x-vorbis+ogg", "audio/x-opus+ogg", "audio/aac")),
    "archives": ("Archives", "\U000f05c4", ("application/zip", "application/x-tar", "application/x-compressed-tar", "application/x-7z-compressed", "application/vnd.rar")),
}


def _gio():
    from gi.repository import Gio
    return Gio


def now(kind: str) -> str:
    app = _gio().AppInfo.get_default_for_type(KINDS[kind][2][0], False)
    return app.get_id() if app else ""


def able(kind: str) -> list[tuple[str, str]]:
    """Programs that say they open this, by name. Hidden entries only when one is chosen: Chrome has two."""
    Gio = _gio()
    chosen = Gio.AppInfo.get_default_for_type(KINDS[kind][2][0], False)
    set_now = chosen.get_id() if chosen else ""
    found = {a.get_id(): a.get_display_name() for a in Gio.AppInfo.get_all_for_type(KINDS[kind][2][0])
             if a.get_id() and (a.should_show() or a.get_id() == set_now)}
    if set_now:             # it may be chosen without saying that it can
        found.setdefault(set_now, chosen.get_display_name())
    return sorted(found.items(), key=lambda a: a[1].lower())


def choose(kind: str, app: str) -> tuple[bool, str]:
    """Only types the program knows follow, except for the browser, where all of them do."""
    Gio = _gio()
    info = next((a for a in Gio.AppInfo.get_all() if a.get_id() == app), None)
    if not info:
        return False, "That program is gone"
    known = set(info.get_supported_types() or ())
    for i, what in enumerate(KINDS[kind][2]):
        if i == 0 or kind == "browser" or what in known:
            try:
                info.set_as_default_for_type(what)
            except Exception as problem:            # noqa: BLE001 - GLib.Error, said to the owner
                return False, str(problem)
    return True, ""


def of(app: str) -> list[str]:
    """What this program could be the default for."""
    return [kind for kind in KINDS if any(key == app for key, _ in able(kind))]


def facts() -> dict:
    return {kind: {"now": now(kind), "able": able(kind)} for kind in KINDS}
