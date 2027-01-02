"""blackwall-theme - regenerate every surface's tokens from one palette.

    blackwall-theme                 # write every target
    blackwall-theme waybar rofi     # write just these
    blackwall-theme --list          # what exists and where it goes
    blackwall-theme --dry-run       # print instead of writing
    blackwall-theme --check         # audit hand-written files against the scale
    blackwall-theme --explain       # contrast before and after repair, current
    blackwall-theme --explain IMG   # the same for any wallpaper, applying nothing
    blackwall-theme --new-theme     # a wallpaper was chosen: own colours give way
    blackwall-theme --out DIR       # write under DIR instead of the live files

Run by `scripts/setwall` immediately after `wallust run`, so a wallpaper change
re-themes the whole rice in one pass.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

from .emit import (code, gtk, hypr, hyprlua, obsidian, opencode, plain, plaincolours, qt, rasi, scss,
                   spicetify, swaync, wa, webui)
from .explain import explain
from .palette import HANDOFF, _from_mapping, load, load_backdrop
from .tokens import build

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))

#: name -> (renderer, destination, one-line description)
TARGETS: dict[str, tuple] = {
    "hyprlua": (hyprlua.hyprlua, ROOT / "hypr" / "lua" / "colors.lua",
                "Hyprland palette, Lua format (0.57+)"),
    "hypr": (hypr.hypr, ROOT / "hypr" / "configs" / "colors.conf",
             "border, shadow and group colours"),
    "hyprtoolkit": (hypr.toolkit, CONFIG / "hypr" / "hyprtoolkit.conf",
                    "Hyprland's own windows (what to share, questions)"),
    "waybar": (gtk.waybar, ROOT / "waybar" / "tokens.css",
               "colours for the bar"),
    "wlogout": (gtk.wlogout, ROOT / "wlogout" / "colors" / "tokens.css",
                "colours for the power menu"),
    "gtk3": (gtk.gtk3, ROOT / ".themes" / "wallust" / "gtk-3.0" / "colors.css",
             "GTK3 app theme (Thunar)"),
    "sweet": (gtk.sweet, ROOT / ".themes" / "wallust" / "gtk-3.0" / "colors.sweet.css",
              "every GTK3 widget in this palette (loaded by gtk-dark.css)"),
    "dialogs": (gtk.dialogs, ROOT / ".themes" / "wallust" / "gtk-3.0" / "colors.dialogs.css",
                "file dialogs as glass (imported by ~/.config/gtk-3.0/gtk.css)"),
    "gtk4": (gtk.gtk4, CONFIG / "gtk-4.0" / "colors.css",
             "GTK4 / libadwaita app theme"),
    "gtk4theme": (gtk.gtk4theme, ROOT / ".themes" / "wallust" / "gtk-4.0" / "gtk.css",
                  "plain GTK4 programs (sound mixer and the like)"),
    "kde": (qt.kde, DATA / "color-schemes" / f"{qt.KDE_NAME}.colors",
            "KDE's own programs"),
    "thunar": (gtk.thunar, ROOT / ".themes" / "wallust" / "gtk-3.0" / "thunar.css",
               "Thunar as glass (imported by ~/.config/gtk-3.0/gtk.css)"),
    "eww": (scss.eww, ROOT / "eww" / "tokens.scss",
            "full token set as SCSS variables"),
    "ewwcolors": (plaincolours.eww_colours, ROOT / "eww" / "colors.scss",
                  "bg/fg/accent, read by archpilot"),
    "rofiwallust": (plaincolours.rofi_colours,
                    ROOT / "rofi" / "colors" / "wallust.rasi",
                    "colours for the type-6 and type-7 launchers"),
    "rofi": (rasi.rofi, ROOT / "rofi" / "shared" / "blackwall.rasi",
             "the shared glass shell for every launcher"),
    "swaync": (swaync.swaync, CONFIG / "swaync" / "style.css",
               "SwayNotificationCenter stylesheet"),
    "mako": (plain.mako, ROOT / "mako" / "config",
             "notification banners"),
    "cava": (plain.cava, ROOT / "cava" / "config",
             "audio visualiser"),
    "kitty": (plain.kitty, ROOT / "kitty" / "colors.conf",
              "all sixteen ANSI colours"),
    "nvim": (plain.nvim, ROOT / "nvim" / "lua" / "custom" / "blackwall_palette.lua",
             "palette table for the colourscheme"),
    "wa": (wa.wa, ROOT / "whatsapp" / "theme.toml",
           "palette for the wa WhatsApp client"),
    "opencode": (opencode.opencode, ROOT / "opencode" / "themes" / "blackwall.json",
                 "colours for opencode"),
    "webui": (webui.webui, CONFIG / "blackwall" / "webui.css",
              "colours for Open WebUI (handed out by ai-gateway)"),
    "qt6ct": (qt.qt6ct, CONFIG / "qt6ct" / "qt6ct.conf",
              "Qt platform theme settings"),
    "qtcolors": (qt.qt6ct_colors,
                 CONFIG / "qt6ct" / "colors" / f"{qt.KV_NAME}.conf",
                 "the twenty-one QPalette roles"),
    "spotify": (spicetify.colors,
                CONFIG / "spicetify" / "Themes" / "blackwall" / "color.ini",
                "Spotify colour slots (needs `spicetify apply`)"),
    "spotifycss": (spicetify.user_css,
                   CONFIG / "spicetify" / "Themes" / "blackwall" / "user.css",
                   "Spotify radii and scrollbar"),
    "kvantum": (qt.kvantum,
                CONFIG / "Kvantum" / qt.KV_NAME / f"{qt.KV_NAME}.kvconfig",
                "Qt widget style, derived from KvMojave"),
    "vscode": (code.code, CONFIG / "Code" / "User" / "settings.json",
               "VS Code colours (merged into its settings)"),
    "cursor": (code.code, CONFIG / "Cursor" / "User" / "settings.json",
               "Cursor colours (merged into its settings)"),
    "obsidian": (obsidian.css, CONFIG / "obsidian" / "blackwall.css",
                 "Obsidian colours (copied into every vault as a snippet)"),
    # Spliced into an existing hand-written file rather than replacing it;
    # see `splice` below and the docstring on plain.tmux.
    "tmux": (plain.tmux, ROOT / "tmux" / "tmux.conf.local",
             "oh-my-tmux theme slots (spliced block)"),
}

BEGIN = "# >>> blackwall theme - generated, do not edit inside this block"
END = "# <<< blackwall theme"
#: Targets written as a marked block inside a hand-written file, because the
#: consumer cannot include a second file. Everything else owns its whole file.
SPLICED = {"tmux"}
#: Targets merged key by key into a JSON file that belongs to the program, and the
#: command that has to exist for it.
MERGED = {"vscode": "code", "cursor": "cursor"}


def merge(path: Path, body: str) -> str | None:
    """Our keys inside the settings already there; None when those cannot be kept."""
    try:
        text = path.read_text()
    except FileNotFoundError:
        return body + "\n"
    try:
        found = json.loads(text or "{}")
    except json.JSONDecodeError:
        return None                                 # comments in it: rewriting would lose them
    if not isinstance(found, dict):
        return None
    return json.dumps(found | json.loads(body), indent=2, ensure_ascii=False) + "\n"


def splice(path: Path, body: str) -> str:
    """Replace the marked block in `path`, or append one if none exists."""
    try:
        current = path.read_text()
    except OSError:
        current = ""
    block = f"{BEGIN}\n{body.rstrip()}\n{END}\n"
    if BEGIN in current and END in current:
        head, rest = current.split(BEGIN, 1)
        _, tail = rest.split(END, 1)
        return head + block + tail.lstrip("\n")
    return current.rstrip("\n") + "\n\n" + block


def redirected(path: Path, out: Path | None) -> Path:
    """Where `path` goes under `--out`: repo files at their repo-relative path,
    ~/.config files under `config/`, ~/.local/share files under `share/`."""
    if out is None:
        return path
    # ROOT first: the repo itself normally lives inside ~/.config.
    if path.is_relative_to(ROOT):
        return out / path.relative_to(ROOT)
    if path.is_relative_to(DATA):
        return out / "share" / path.relative_to(DATA)
    return out / "config" / path.relative_to(CONFIG)


# --------------------------------------------------------------------------
# check: the one hole the GTK-CSS limitation leaves open
# --------------------------------------------------------------------------

#: GTK's CSS has only `@define-color`, so radii cannot be passed as tokens and
#: have to be literals in the hand-written stylesheets. That is safe as long as
#: the literals stay on the scale, which is what this audits.
SCALE = {"22px", "18px", "12px", "8px", "999px", "0px", "0", "100%"}
CHECKED = (
    "waybar/style.css",
    "wlogout/style.css",
    "eww/eww.scss",
    "eww/scss/common.scss",
    "eww/scss/control_center.scss",
)
_RADIUS = re.compile(r"border-radius\s*:\s*([^;]+);")


def check() -> int:
    problems = 0
    for rel in CHECKED:
        path = ROOT / rel
        if not path.is_file():
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            found = _RADIUS.search(line)
            if not found:
                continue
            for value in found.group(1).split():
                value = value.strip()
                # SCSS variables resolve to the scale by construction.
                if value.startswith("$") or value in SCALE:
                    continue
                print(f"{rel}:{number}: radius {value!r} is off the scale "
                      f"({', '.join(sorted(SCALE - {'0', '0px'}))})")
                problems += 1
    if problems:
        print(f"\n{problems} off-scale radii")
    else:
        print(f"all radii on the scale across {len(CHECKED)} files")
    return 1 if problems else 0


# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="blackwall-theme",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("targets", nargs="*", help="targets to write (default: all)")
    parser.add_argument("--list", action="store_true", help="show targets and exit")
    parser.add_argument("--dry-run", action="store_true", help="print, do not write")
    parser.add_argument("--check", action="store_true",
                        help="audit hand-written files against the radius scale")
    parser.add_argument("--palette", type=Path, default=None,
                        help="read this palette JSON instead of the usual sources")
    parser.add_argument("--wallpaper", type=Path, default=None,
                        help="measure this image as what is behind the text "
                             "(default: the current wallpaper)")
    parser.add_argument("--explain", nargs="?", const="", metavar="IMAGE",
                        help="show contrast before and after repair, and stop")
    parser.add_argument("--derive", metavar="IMAGE",
                        help="write the palette of a picture that wallust itself "
                             "refuses (setwall's last try), and stop")
    parser.add_argument("--new-theme", action="store_true",
                        help="switch off the owner's own colours (setwall does, "
                             "for a chosen wallpaper), and stop")
    parser.add_argument("--out", type=Path, default=None,
                        help="write every target under this directory instead")
    parser.add_argument("-q", "--quiet", action="store_true")
    args = parser.parse_args(argv)

    if args.list:
        width = max(len(n) for n in TARGETS)
        for name, (_, path, what) in TARGETS.items():
            shown = str(path).replace(str(Path.home()), "~")
            print(f"{name:<{width}}  {what}\n{'':<{width}}  -> {shown}")
        return 0

    if args.check:
        return check()

    if args.new_theme:
        from .own import give_way

        give_way()
        return 0

    if args.derive:
        from .wallust import derive

        data = derive(Path(args.derive).expanduser().resolve())
        if data is None:
            return 1
        HANDOFF.parent.mkdir(parents=True, exist_ok=True)
        HANDOFF.write_text(json.dumps(data, indent=2) + "\n")
        return 0

    if args.explain is not None:
        if args.explain:
            from .wallust import derive

            image = Path(args.explain).expanduser().resolve()
            data = derive(image) if image.is_file() else None
            if data is None:
                parser.error(f"wallust could not read {args.explain}")
            found = _from_mapping(data, f"wallust ({image.name})")
            palette = load_backdrop(found, image)
        else:
            palette = load(args.palette, args.wallpaper)
        print(explain(palette))
        return 0

    unknown = set(args.targets) - set(TARGETS)
    if unknown:
        parser.error(f"unknown target(s): {', '.join(sorted(unknown))}")
    wanted = args.targets or list(TARGETS)

    palette = load(args.palette, args.wallpaper)
    tokens = build(palette)

    if not args.quiet and not args.dry_run:
        print(f"palette: {palette.source}"
              f"  bg {tokens.bg.hex6}  fg {tokens.fg.hex6}"
              f"  accent {tokens.accent.hex6}")

    written = 0
    for name in wanted:
        render, live, _ = TARGETS[name]
        path = redirected(live, args.out)
        body = render(tokens)
        if name in SPLICED:
            body = splice(live, body)
        if name in MERGED:
            if not args.out and not args.dry_run and not shutil.which(MERGED[name]):
                written += 1
                continue                            # not installed here
            body = merge(live, body)
            if body is None:
                written += 1
                if not args.quiet:
                    print(f"  {name:<8} left alone: {live} has comments in it")
                continue
        if args.dry_run:
            print(f"\n{'=' * 8} {name} -> {path} {'=' * 8}\n{body}")
            continue
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
        except OSError as error:
            print(f"  {name}: {error}", file=sys.stderr)
            continue
        if name == "obsidian" and not args.out:
            obsidian.place(path)
        if name == "kvantum":
            note = qt.prepare(path, tokens)
            if note and not args.quiet:
                print(f"  {'':<8} {note}")
        if name == "kde" and not args.out:
            whole = CONFIG / "kdeglobals"
            whole.write_text(qt.choose_kde(whole.read_text() if whole.exists() else "", tokens))
        written += 1
        if not args.quiet:
            shown = str(path).replace(str(Path.home()), "~")
            print(f"  {name:<8} {shown}")

    if not args.quiet and not args.dry_run:
        print(f"{written}/{len(wanted)} written")
    return 0 if args.dry_run or written == len(wanted) else 1


if __name__ == "__main__":
    raise SystemExit(main())
