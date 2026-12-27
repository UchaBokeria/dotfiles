"""The page of Reminders where the song of an alarm is chosen: Spotify's own search, in our look.

Spotify's app does the searching, see blackwall-songs.js: it comes to a door
that is open on this machine only while this page is shown."""
from __future__ import annotations

import json
import re
import subprocess
from urllib.parse import quote, urlsplit

import gi

gi.require_version("Soup", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango, Soup  # noqa: E402

from .due import said, spotify_uri  # noqa: E402
from .kit import glide, glyph  # noqa: E402

PORT = 47893            # the same number is in blackwall-songs.js
PAGE = "https://xpui.app.spotify.com"
PARTS = [("recent", "Played lately"), ("liked", "Liked songs"), ("playlists", "Playlists")]
STARTS = 30             # seconds Spotify may take to come
MOST = 3_000_000        # bytes of a cover


def css(t) -> str:
    return f"""
.songs {{ padding: 20px 14px 0 14px; }}
.songs .title {{ font-size: {t.size(20)}; }}
.round {{ font-family: {t.font_icon}; font-size: {t.size(17)}; background: {t.raised_hi.css}; color: {t.fg.css}; border: none; box-shadow: inset 0 0 0 1px {t.edge.css};
          border-radius: 999px; min-width: 34px; min-height: 34px; padding: 0; }}
.round:hover {{ background: {t.hover.css}; }}
.song {{ background: transparent; border: none; box-shadow: none; border-radius: 14px; padding: 7px 10px; transition: background 160ms; }}
.song:hover, .song:focus-visible {{ background: {t.hover.css}; }}
.song.on {{ background: {t.accent_lo.css}; }}
.song {{ color: {t.fg.css}; }}
.song .about {{ font-size: {t.size(14)}; color: {t.fg.css}; }}
.song .glyph {{ font-size: {t.size(17)}; color: {t.accent.css}; }}
.cover {{ border-radius: 9px; background: {t.sunken_deep.css}; }}
.cover .glyph {{ color: {t.faint.css}; }}
.head {{ font-size: {t.size(13)}; font-weight: 700; color: {t.muted.css}; margin: 14px 10px 5px 10px; }}
.wait {{ font-size: {t.size(15)}; color: {t.muted.css}; }}
"""


def link_title(answer: bytes) -> tuple[str, str]:
    """Name and cover of a pasted link, from Spotify's public page about links."""
    try:
        about = json.loads(answer)
        return str(about.get("title") or "Spotify link"), str(about.get("thumbnail_url") or "")
    except (ValueError, AttributeError):
        return "Spotify link", ""


def clean(items) -> list[dict]:
    """Only what a row needs, and only songs, albums and playlists that can be played."""
    out, seen = [], set()
    for one in items if isinstance(items, list) else []:
        uri = spotify_uri(str(one.get("uri", ""))) if isinstance(one, dict) else ""
        if uri and uri not in seen and one.get("title"):
            seen.add(uri)
            out.append({"uri": uri, "title": str(one["title"]), "about": str(one.get("about") or ""), "cover": str(one.get("cover") or "")})
    return out


class Door:
    """Where Spotify's page comes to be asked."""

    def __init__(self, came):
        self.came, self.line, self.jobs, self.count = came, None, {}, 0
        self.server = Soup.Server()
        self.server.add_handler("/", lambda _s, message, *_: message.set_status(204, None))
        # Any page in a browser can knock here; only Spotify's own gets in.
        self.server.add_websocket_handler("/songs", PAGE, None, self.enter)
        self.server.listen_local(PORT, Soup.ServerListenOptions.IPV4_ONLY)

    def enter(self, _server, _message, _path, line) -> None:
        self.line = line
        line.set_max_incoming_payload_size(2_000_000)
        line.connect("message", self.heard)
        line.connect("closed", lambda gone: setattr(self, "line", None) if self.line is gone else None)
        self.came()

    def ask(self, what: str, text: str, then) -> None:
        self.count += 1
        self.jobs[self.count] = then
        if self.line:
            self.line.send_text(json.dumps({"id": self.count, "ask": what, "text": text}))

    def heard(self, _line, _kind, data) -> None:
        try:
            told = json.loads(data.get_data())
            then = self.jobs.pop(told["id"])
        except (ValueError, KeyError, TypeError):
            return
        then(clean(told.get("items")), str(told.get("error") or ""))

    def close(self) -> None:
        self.server.disconnect()
        if self.line:
            self.line.close(Soup.WebsocketCloseCode.NORMAL, None)


class Songs(Gtk.Box):
    def __init__(self, done, back):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10, css_classes=["songs"])
        self.done, self.back = done, back
        self.door, self.wait, self.asked, self.chosen = None, 0, 0, ""
        self.net = Soup.Session(timeout=10, max_conns_per_host=8)
        self.covers: dict[str, Gdk.Texture] = {}
        self.home: dict[str, list[dict]] = {}

        top = Gtk.Box(spacing=12)
        leave = Gtk.Button(label="󰁍", css_classes=["round"], tooltip_text="Back", valign=Gtk.Align.CENTER, can_focus=False)
        leave.connect("clicked", lambda *_: back())
        top.append(leave)
        top.append(Gtk.Label(label="Alarm song", css_classes=["title"], xalign=0, hexpand=True))
        self.append(top)
        write = Gtk.Box(css_classes=["write"], spacing=10)
        write.append(glyph("󰍉"))
        self.field = Gtk.Text(placeholder_text="Search Spotify, or paste a link", hexpand=True)
        self.field.connect("changed", lambda *_: self.typed())
        self.field.connect("activate", lambda *_: self.first())
        write.append(self.field)
        self.append(write)

        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_bottom=14)
        self.scroll = Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        glide(self.scroll)
        calm = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        self.turning = Gtk.Spinner(width_request=26, height_request=26, halign=Gtk.Align.CENTER)
        calm.append(self.turning)
        self.word = Gtk.Label(css_classes=["wait"], wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=34)
        calm.append(self.word)
        self.again = Gtk.Button(label="Start Spotify again", css_classes=["chip"], halign=Gtk.Align.CENTER, visible=False)
        self.again.connect("clicked", lambda *_: self.restart())
        calm.append(self.again)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=160, vexpand=True)
        self.stack.add_named(self.scroll, "list")
        self.stack.add_named(calm, "calm")
        self.append(self.stack)

    # ---- coming and going
    def enter(self, chosen: str) -> None:
        self.chosen = chosen
        self.field.set_text("")
        self.field.grab_focus()
        if not self.door:
            try:
                self.door = Door(self.came)
            except GLib.Error:                  # another Reminders window has it open
                self.calm("Another window is choosing a song already", False)
                return
        if self.home:
            self.show_home()
        else:
            self.look_for_spotify()

    def leave(self) -> None:
        """The door is shut as soon as the page is: Spotify finds nobody then."""
        self.stop_waiting()
        if self.door:
            self.door.close()
            self.door = None

    def look_for_spotify(self) -> None:
        runs = bool(said("pgrep", "-x", "spotify"))
        self.calm("Asking Spotify…" if runs else "Opening Spotify…")
        if not runs:
            # On an empty workspace, without going there: it is only needed to answer.
            subprocess.Popen(["hyprctl", "dispatch", 'hl.dsp.exec_cmd("spotify", { workspace = "emptyn silent" })'], stdout=subprocess.DEVNULL)
        self.stop_waiting()
        self.wait = GLib.timeout_add_seconds(8 if runs else STARTS, self.nobody)

    def nobody(self) -> bool:
        self.wait = 0
        self.calm("Spotify does not answer. It may have been open since before this was installed, or it is signed out", False, True)
        return False

    def restart(self) -> None:
        subprocess.run(["pkill", "-x", "spotify"], check=False)
        self.calm("Opening Spotify…")
        GLib.timeout_add(1500, lambda: self.door and self.look_for_spotify() and False)

    def stop_waiting(self) -> None:
        if self.wait:
            GLib.source_remove(self.wait)
            self.wait = 0

    def came(self) -> None:
        self.stop_waiting()
        self.home = {}
        for part, _title in PARTS:
            self.door.ask(part, "", lambda items, _error, p=part: self.got(p, items))
        if self.field.get_text().strip():
            self.search()

    def got(self, part: str, items: list[dict]) -> None:
        self.home[part] = items
        if not self.field.get_text().strip():
            self.show_home()

    # ---- searching
    def typed(self) -> None:
        self.asked += 1
        turn = self.asked
        GLib.timeout_add(260, lambda: (turn == self.asked and self.door and self.search()) and False)

    def search(self) -> None:
        text = self.field.get_text().strip()
        if not text:
            self.show_home() if self.home else None
            return
        turn = self.asked
        if uri := spotify_uri(text):
            self.pasted(uri, turn)
        elif self.door.line:
            self.door.ask("search", text, lambda items, error: turn == self.asked and self.results(items, error))

    def results(self, items: list[dict], error: str) -> None:
        songs = [one for one in items if one["uri"].startswith("spotify:track:")]
        more = [one for one in items if one not in songs]
        if not items:
            self.calm(f"Spotify could not search: {error}" if error else "Nothing of that name", False)
            return
        self.fill([("Songs", songs), ("Albums and playlists", more)])

    def pasted(self, uri: str, turn: int) -> None:
        address = "https://open.spotify.com/oembed?url=" + quote("https://open.spotify.com/" + uri.split(":", 1)[1].replace(":", "/"), safe="")

        def told(net, answer) -> None:
            try:
                title, cover = link_title(net.send_and_read_finish(answer).get_data())
            except GLib.Error:
                title, cover = "Spotify link", ""
            if turn == self.asked:
                self.fill([("The link", [{"uri": uri, "title": title, "about": uri.split(":")[1].capitalize(), "cover": cover}])])
        self.net.send_and_read_async(Soup.Message.new("GET", address), GLib.PRIORITY_DEFAULT, None, told)

    # ---- drawing
    def calm(self, words: str, turns: bool = True, again: bool = False) -> None:
        self.word.set_label(words)
        self.turning.set_visible(turns)
        self.turning.set_spinning(turns)
        self.again.set_visible(again)
        self.stack.set_visible_child_name("calm")

    def show_home(self) -> None:
        parts = [(title, self.home.get(key, [])[:12 if key == "recent" else 50]) for key, title in PARTS]
        if any(items for _title, items in parts):
            self.fill(parts)
        elif len(self.home) == len(PARTS):
            self.calm("Search for a song", False)

    def fill(self, parts: list[tuple[str, list[dict]]]) -> None:
        while child := self.list.get_first_child():
            self.list.remove(child)
        for title, items in parts:
            if items:
                self.list.append(Gtk.Label(label=title, css_classes=["head"], xalign=0))
            for one in items:
                self.list.append(self.row(one))
        self.scroll.get_vadjustment().set_value(0)
        self.stack.set_visible_child_name("list")

    def row(self, one: dict) -> Gtk.Button:
        line = Gtk.Box(spacing=12)
        frame = Gtk.Overlay(css_classes=["cover"], overflow=Gtk.Overflow.HIDDEN, width_request=44, height_request=44, valign=Gtk.Align.CENTER)
        frame.set_child(glyph("󰎈"))
        picture = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, can_shrink=True)
        frame.add_overlay(picture)
        self.cover(one["cover"], picture)
        line.append(frame)
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, hexpand=True, valign=Gtk.Align.CENTER)
        words.append(Gtk.Label(label=one["title"], css_classes=["about"], xalign=0, ellipsize=Pango.EllipsizeMode.END))
        if one["about"]:
            words.append(Gtk.Label(label=one["about"], css_classes=["at"], xalign=0, ellipsize=Pango.EllipsizeMode.END))
        line.append(words)
        on = one["uri"] == self.chosen
        if on:
            line.append(glyph("󰄬"))
        button = Gtk.Button(child=line, css_classes=["song"] + (["on"] if on else []))
        name = one["title"] + (f", {one['about']}" if one["about"] and one["uri"].startswith("spotify:track:") else "")
        button.connect("clicked", lambda *_: self.done({"uri": one["uri"], "title": name}))
        button.one = one
        return button

    def first(self) -> None:
        """Enter takes the first one found."""
        child = self.list.get_first_child()
        while child and not isinstance(child, Gtk.Button):
            child = child.get_next_sibling()
        if child and self.field.get_text().strip() and self.stack.get_visible_child_name() == "list":
            child.emit("clicked")

    def cover(self, address: str, picture: Gtk.Picture) -> None:
        if address in self.covers:
            picture.set_paintable(self.covers[address])
            return
        there = urlsplit(address)
        if there.scheme != "https" or not re.fullmatch(r"([\w-]+\.)*(scdn\.co|spotifycdn\.com)", there.hostname or ""):
            return

        def came(net, answer) -> None:
            try:
                data = net.send_and_read_finish(answer)
                if data.get_size() < MOST:
                    self.covers[address] = Gdk.Texture.new_from_bytes(data)
                    picture.set_paintable(self.covers[address])
            except GLib.Error:
                pass                            # the note sign stays
        self.net.send_and_read_async(Soup.Message.new("GET", address), GLib.PRIORITY_LOW, None, came)

