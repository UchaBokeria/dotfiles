"""The window that adds, changes or deletes one SSH server (scripts/blackwall-ssh form)."""
from __future__ import annotations

import os
import subprocess
import threading
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

os.environ.setdefault("GSK_RENDERER", "cairo")      # Vulkan would wake the NVIDIA card

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
# key, name, what to type
ROWS = [
    ("title", "Title", "how you call it"),
    ("alias", "Alias", "short; you type: ssh alias"),
    ("host", "Server", "example.com or 203.0.113.7"),
    ("user", "User", "root"),
    ("port", "Port", "22"),
    ("key", "Key", "none"),
    ("password", "Password", ""),
    ("through", "Through", "directly"),
]


def password_window():
    loader = SourceFileLoader("blackwall_password", str(SCRIPTS / "blackwall-password"))
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def keys() -> list[str]:
    """Private keys in ~/.ssh: files that begin like one."""
    found = []
    for path in sorted((Path.home() / ".ssh").iterdir()):
        try:
            if path.is_file() and path.open("rb").read(40).startswith(b"-----BEGIN") and b"PUBLIC" not in path.open("rb").read(40):
                found.append(f"~/.ssh/{path.name}")
        except OSError:
            pass
    return found


def main(ssh, alias: str) -> int:
    pw = password_window()
    Gdk, GLib, Gtk = pw.Gdk, pw.GLib, pw.Gtk
    from .kit import menu_css, pick

    def more(t) -> str:
        return menu_css(t) + f"""
.label {{ color: {t.muted.css}; font-size: 13px; }}
.wrong {{ color: {t.bad.css}; font-size: 12px; font-weight: 600; }}
.field text placeholder {{ color: {t.faint.css}; }}
.pick .glyph {{ font-family: {t.font_icon}; }}
button.pick {{ border-radius: 12px; box-shadow: none; background: transparent; }}
button.pick:hover {{ background: {t.hover.css}; }}
button.bad {{ color: {t.bad.css}; }}
button.yes {{ background: {t.bad.css}; color: #fff; border-radius: 12px; }}
button.no {{ border-radius: 12px; }}
"""

    def build(app) -> None:
        app.colours = pw.follow(lambda t: pw.css(t) + more(t))
        old = ssh.find(alias) if alias else None
        account = ssh.account_of(alias) if old else ""
        window = Gtk.ApplicationWindow(application=app, title="SSH server", resizable=False, decorated=False, default_width=500)
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        for side in ("top", "bottom", "start", "end"):
            getattr(page, f"set_margin_{side}")(22)
        head = Gtk.Box(spacing=14)
        head.append(Gtk.Label(label="󰒋", css_classes=["lock"], valign=Gtk.Align.CENTER))
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, valign=Gtk.Align.CENTER, hexpand=True)
        words.append(Gtk.Label(label=(old["title"] or old["alias"]) if old else "New SSH server", css_classes=["title"], xalign=0))
        words.append(Gtk.Label(label="Kept in ~/.ssh/config; the password in the keyring", css_classes=["detail"], xalign=0))
        head.append(words)
        page.append(head)

        def menu(over, choices) -> None:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            pop = Gtk.Popover(child=box, has_arrow=False)
            pop.set_parent(over)
            pop.connect("closed", lambda p: GLib.idle_add(lambda: p.unparent() and False))
            for sign, name, act in choices:
                box.append(pick(sign, name, lambda a=act: (pop.popdown(), a())))
            pop.popup()

        entries = {}
        grid = Gtk.Grid(row_spacing=9, column_spacing=14)
        for at, (key, name, hint) in enumerate(ROWS):
            grid.attach(Gtk.Label(label=name, css_classes=["label"], xalign=0), 0, at, 1, 1)
            field = Gtk.Box(css_classes=["field"], spacing=4, hexpand=True)
            secret = key == "password"
            text = Gtk.Text(text=(old or {}).get(key, ""), placeholder_text=hint, hexpand=True, visibility=not secret)
            focus = Gtk.EventControllerFocus()
            focus.connect("enter", lambda *_a, f=field: f.add_css_class("focused"))
            focus.connect("leave", lambda *_a, f=field: f.remove_css_class("focused"))
            text.add_controller(focus)
            text.connect("activate", lambda *_: save())
            field.append(text)
            if secret:
                eye = Gtk.Button(label=pw.EYE, css_classes=["eye"], can_focus=False, tooltip_text="Show the password")

                def look(*_, text=text, eye=eye):
                    text.set_visibility(not text.get_visibility())
                    eye.set_label(pw.EYE_OFF if text.get_visibility() else pw.EYE)
                eye.connect("clicked", look)
                field.append(eye)
            if key in ("key", "through"):
                button = Gtk.Button(label="󰅀", css_classes=["eye"], can_focus=False, tooltip_text="Choose")

                def choices(*_, key=key, text=text, button=button):
                    names = keys() if key == "key" else [s["alias"] for s in ssh.servers()
                                                         if s["alias"] not in (alias, s["host"])]
                    menu(button, [("󰅖", ROWS[[r[0] for r in ROWS].index(key)][2].capitalize(), lambda: text.set_text(""))] + [
                        ("󰌋" if key == "key" else "󰒍", n.removeprefix("~/.ssh/"), lambda n=n: text.set_text(n)) for n in names])
                button.connect("clicked", choices)
                field.append(button)
            entries[key] = text
            grid.attach(field, 1, at, 1, 1)
        page.append(grid)

        # The keyring may be locked and ask, so it is read beside the window.
        kept = {"password": None}

        def fetched(found: str) -> bool:
            kept["password"] = found
            entries["password"].set_placeholder_text("asked for when it is needed")
            if found and not entries["password"].get_text():
                entries["password"].set_text(found)
            return False
        entries["password"].set_placeholder_text("…" if old else "asked for when it is needed")
        if old:
            threading.Thread(target=lambda: GLib.idle_add(fetched, ssh.password(account)), daemon=True).start()

        wrong = Gtk.Label(css_classes=["wrong"], xalign=0, wrap=True, max_width_chars=56, visible=False)
        page.append(wrong)
        foot = Gtk.Box(spacing=8)
        if old:
            gone = Gtk.Button(label="Delete", css_classes=["bad"])
            gone.connect("clicked", lambda *_: sure(gone))
            foot.append(gone)
        foot.append(Gtk.Box(hexpand=True))
        cancel, go = Gtk.Button(label="Cancel"), Gtk.Button(label="Save", css_classes=["go"])
        cancel.connect("clicked", lambda *_: app.quit())
        go.connect("clicked", lambda *_: save())
        foot.append(cancel)
        foot.append(go)
        page.append(foot)

        def say(text: str) -> None:
            wrong.set_label(text)
            wrong.set_visible(bool(text))

        def sure(over) -> None:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            box.append(Gtk.Label(label=f"Delete {old['title'] or alias}?", css_classes=["sure"], xalign=0))
            answers = Gtk.Box(homogeneous=True, spacing=6, margin_start=4, margin_end=4, margin_bottom=4)
            pop = Gtk.Popover(child=box, has_arrow=False, position=Gtk.PositionType.TOP)
            pop.set_parent(over)

            def remove(*_):
                problem = ssh.delete(alias)
                pop.popdown()
                say(problem) if problem else app.quit()
            for name, style, act in (("Cancel", "no", lambda *_: pop.popdown()), ("Delete", "yes", remove)):
                button = Gtk.Button(label=name, css_classes=[style])
                button.connect("clicked", act)
                answers.append(button)
            box.append(answers)
            pop.popup()

        def save() -> None:
            new = {key: text.get_text().strip() for key, text in entries.items() if key != "password"}
            secret = entries["password"].get_text()
            if problem := ssh.save(new, alias):
                say(problem)
                return
            now = ssh.account_of(new["alias"])
            # Not read yet and nothing typed: nothing is known, so nothing changes.
            if secret and (secret != kept["password"] or now != account):
                if not ssh.remember(now, secret):
                    say("The server is saved, but the keyring did not take the password")
                    return
            elif not secret and kept["password"]:
                ssh.forget(account)
            app.quit()

        control = Gtk.EventControllerKey()
        control.connect("key-pressed", lambda _c, key, *_: key == Gdk.KEY_Escape and (app.quit() or True))
        window.add_controller(control)
        window.set_child(page)
        window.present()
        entries["title"].grab_focus()

    app = Gtk.Application(application_id="dev.blackwall.password", flags=1 << 5)
    app.connect("activate", build)
    app.run([])
    # Back to the list it was opened from.
    subprocess.Popen([str(SCRIPTS / "blackwall-launch"), "list", "-show", "ssh"], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0
