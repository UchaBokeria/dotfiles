"""The readability promises, held against palettes built to break them.

The promises are stated here again, in numbers, on purpose: checking repair.py
with its own audit function alone would pass just as happily if both were wrong.
"""

from __future__ import annotations

import json
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from blackwall_theme import backdrop as backdrop_mod  # noqa: E402
from blackwall_theme import palette as palette_mod  # noqa: E402
from blackwall_theme.backdrop import Backdrop  # noqa: E402
from blackwall_theme.color import BLACK, WHITE, Colour  # noqa: E402
from blackwall_theme.emit import plain  # noqa: E402
from blackwall_theme.repair import broken, repair, surfaces  # noqa: E402
from blackwall_theme.tokens import build  # noqa: E402


def hexes(text: str) -> list[Colour]:
    return [Colour.parse(h) for h in text.split()]


def make(bg: str, fg: str, colours: list[str],
         backdrop: Backdrop | None = None) -> palette_mod.Palette:
    """A palette shaped like wallust's: brights repeat the normal colours."""
    black, *six, white, dim = colours
    ansi = [black, *six, white, dim, *six, white]
    data = {"background": bg, "foreground": fg, "cursor": fg,
            **{f"color{i}": c for i, c in enumerate(ansi)}}
    base = palette_mod._from_mapping(data, "test")
    return palette_mod.replace(base, backdrop=backdrop)


def seen(typical: str, brightest: str, material: str = "glass") -> Backdrop:
    return Backdrop(Colour.parse(typical), Colour.parse(brightest), material)


NASTY = {
    "all white": ("#FFFFFF", "#FFFFFF", ["#FFFFFF"] * 9),
    "all black": ("#000000", "#000000", ["#000000"] * 9),
    "all mid grey": ("#808080", "#808080", ["#808080"] * 9),
    "one hue": ("#0A1030", "#4060C0",
                "#101840 #203080 #2840A0 #3050B0 #3860C0 #4070D0 #5080E0"
                " #6090F0 #182858".split()),
    "all pastel": ("#FDF6F0", "#F0E0E8",
                   "#F5E6E8 #F8D0D8 #D8F0D8 #F8F0C8 #D0E0F8 #EAD8F0 #D0F0F0"
                   " #FAFAFA #E8E0E4".split()),
    "greyscale": ("#1F1F1F", "#B7B7B7",
                  "#252525 #252525 #404040 #555555 #6A6A6A #808080 #959595"
                  " #AAAAAA #555555".split()),
    "two colours": ("#101018", "#E0E0F0",
                    "#202028 #C04080 #3090C0 #C04080 #3090C0 #C04080 #3090C0"
                    " #E0E0F0 #606070".split()),
    "neon": ("#2A0040", "#00FFFF",
             "#400060 #0000FF #FF00FF #00FF00 #FF0000 #FFFF00 #00FFFF"
             " #FF00FF #7000A0".split()),
    "light theme": ("#F4F4F6", "#18181C",
                    "#E0E0E4 #B03030 #307040 #806000 #3050A0 #803080 #206070"
                    " #303038 #90909A".split()),
}

BACKDROPS = {
    "none": None,
    "black": seen("#000000", "#000000"),
    "white, glass": seen("#FFFFFF", "#FFFFFF"),
    "white, plain blur": seen("#FFFFFF", "#FFFFFF", "blur"),
    "mid, plain blur": seen("#606060", "#C0C0C0", "blur"),
}


def assert_promises(palette: palette_mod.Palette) -> None:
    fixed = repair(palette)
    p, s = fixed.palette, fixed.surfaces
    on = (s.bg, s.typical, s.brightest)

    def holds(colour: Colour, floors: tuple, role: str) -> None:
        for back, floor in zip(on, floors):
            assert colour.contrast(back) >= floor, (role, colour.hex6, back.hex6)

    assert p.bg.luminance < 0.02 and p.bg.oklch[0] < 0.24
    # The surface itself has to stay dark, or nothing on it can be promised.
    assert s.brightest.luminance <= 0.065
    holds(p.fg, (7, 7, 7), "foreground")
    assert p.fg.contrast(s.bar) >= 7
    for i in (7, 15):
        holds(p[i], (7, 7, 7), f"color{i}")
    for i in (1, 2, 3, 4, 5, 6, 9, 10, 11, 12, 13, 14):
        holds(p[i], (4.5, 4.25, 3.5), f"color{i}")
    holds(p.accent, (4.5, 4.25, 3.5), "accent")
    holds(p[8], (3, 3, 3), "color8")
    holds(p.cursor, (3, 3, 3), "cursor")
    # Black is a fill: seen on the background, and light text sits on it.
    assert p[0].contrast(p.bg) >= 1.2 and p.fg.contrast(p[0]) >= 4.5

    for base in (0, 8):
        red, green, yellow = p[base + 1], p[base + 2], p[base + 3]
        _, chroma, hue = red.oklch
        assert chroma >= 0.05 and (hue <= 62 or hue >= 353), ("red", red.hex6)
        _, chroma, hue = green.oklch
        assert chroma >= 0.05 and 103 <= hue <= 182, ("green", green.hex6)
        _, chroma, hue = yellow.oklch
        assert chroma < 0.05 or 63 <= hue <= 114, ("yellow", yellow.hex6)
        assert red.distance(p.fg) >= 0.045 and green.distance(p.fg) >= 0.045
    for i in range(1, 7):
        for j in range(i + 1, 7):
            assert p[i].distance(p[j]) >= 0.044, (i, j, p[i].hex6, p[j].hex6)
    assert broken(p, s) == []


class TestPromises:
    @pytest.mark.parametrize("behind", BACKDROPS)
    @pytest.mark.parametrize("name", NASTY)
    def test_nasty_palette(self, name, behind):
        assert_promises(make(*NASTY[name], backdrop=BACKDROPS[behind]))

    def test_random_palettes(self):
        rng = random.Random(20261227)

        def colour() -> str:
            return "#%06X" % rng.randrange(1 << 24)

        for _ in range(150):
            back = None
            if rng.random() < 0.7:
                low, high = sorted((colour(), colour()),
                                   key=lambda h: Colour.parse(h).luminance)
                back = seen(low, high, rng.choice(("glass", "blur")))
            assert_promises(make(colour(), colour(),
                                 [colour() for _ in range(9)], back))

    def test_every_grey_wallpaper_gets_six_hues(self):
        p = repair(make(*NASTY["greyscale"])).palette
        assert all(p[i].oklch[1] >= 0.05 for i in range(1, 7))

    def test_repair_is_stable(self):
        """Its own output must pass through it untouched: eww/colors.scss is
        both written from the tokens and a fallback palette source."""
        for spec in NASTY.values():
            once = repair(make(*spec)).palette
            twice = repair(once)
            assert twice.palette.ansi == once.ansi
            assert twice.palette.fg == once.fg

    def test_background_keeps_a_hint_of_its_hue(self):
        out = repair(make("#E8D0F8", "#FFFFFF", ["#888888"] * 9)).palette.bg
        raw = Colour.parse("#E8D0F8")
        assert abs(out.oklch[2] - raw.oklch[2]) < 25
        assert 0 < out.oklch[1] <= 0.04

    def test_a_repaired_status_colour_is_not_washed_out(self):
        dull = ["#202020", "#3A2424", "#243A24", "#3A3624", "#8090C0",
                "#B090B0", "#90B0B0", "#E0E0E0", "#909090"]
        fixed = repair(make("#101010", "#E8E0E0", dull)).palette
        for i in (1, 2, 3):
            assert fixed[i].oklch[1] >= 0.085, (i, fixed[i].hex6)

    def test_the_accent_stays_the_wallpapers(self):
        """color1 becomes a red, but selections stay the wallpaper's blue."""
        fixed = repair(make(*NASTY["one hue"])).palette
        assert 230 < fixed.accent.oklch[2] < 300
        assert fixed.ansi[1] != fixed.accent


# ------------------------------------------------------- the current look ----

#: The palette in the repo (kitty/colors.conf) and the backdrop measured from
#: the wallpaper it came from, dock-speedboat-night.jpg.
CURRENT_WALLPAPER = ROOT.parent / "wallpapers" / "dock-speedboat-night.jpg"
CURRENT_BACKDROP = Backdrop(Colour.parse("#4F332F"), Colour.parse("#74A6AF"),
                            "glass", top=Colour.parse("#A5C8CB"))


def repo_palette(backdrop: Backdrop | None) -> palette_mod.Palette:
    text = (ROOT.parent / "kitty" / "colors.conf").read_text()
    data = dict(re.findall(
        r"^(background|foreground|cursor|color\d+)\s+(#[0-9A-Fa-f]{6})",
        text, re.M))
    assert len(data) == 19
    return palette_mod.replace(palette_mod._from_mapping(data, "repo"),
                               backdrop=backdrop)


class TestCurrentLookIsKept:
    """The palette the owner is looking at today must not move."""

    #: Frozen copy, so that a later `setwall` rewriting kitty/colors.conf does
    #: not quietly change what this test is about.
    FROZEN = ("#111211", "#F0F8F7",
              "#393A39 #C56B3D #888E3D #B4ABA9 #7EB7C0 #BCBA93 #D3EBE9"
              " #E1EDEC #9DA6A5".split())

    @pytest.mark.parametrize("backdrop", [None, CURRENT_BACKDROP])
    def test_nothing_changes(self, backdrop):
        palette = make(*self.FROZEN, backdrop=backdrop)
        palette = palette_mod.replace(palette, cursor=Colour.parse("#BCC39A"))
        fixed = repair(palette)
        assert fixed.changes == ()
        assert fixed.palette.ansi == palette.ansi
        assert fixed.palette.accent == palette.accent

    def test_tokens_and_opacities_are_the_old_ones(self):
        t = build(make(*self.FROZEN, backdrop=CURRENT_BACKDROP))
        assert t.term_opacity == "0.40"
        assert (t.glass.a, t.thin.a) == (0.68, 0.55)
        assert (t.muted.a, t.faint.a) == (0.74, 0.52)
        assert t.link.hex6 == "#78AEC5"
        assert (t.warn.hex6, t.bad.hex6, t.good.hex6) == (
            "#E4B363", "#D2696A", "#7FB88A")

    @pytest.mark.skipif(shutil.which("magick") is None
                        or not CURRENT_WALLPAPER.is_file(),
                        reason="needs ImageMagick and the wallpaper")
    def test_nothing_changes_over_the_real_wallpaper(self):
        backdrop = backdrop_mod.measure(CURRENT_WALLPAPER, "glass")
        palette = palette_mod.replace(make(*self.FROZEN, backdrop=backdrop),
                                      cursor=Colour.parse("#BCC39A"))
        fixed = repair(palette)
        assert fixed.changes == ()
        assert fixed.surfaces.term_opacity == 0.40
        assert fixed.surfaces.bar_alpha == 0.55
        assert fixed.surfaces.panel_alpha == 0.68

    def test_the_committed_palette_is_already_good(self):
        palette = repo_palette(None)
        assert repair(palette).changes == ()


# --------------------------------------------------------------- surfaces ----

class TestBackdrop:
    def test_glass_numbers_match_the_compositor_config(self):
        """backdrop.py predicts what glass.lua draws; they must not drift."""
        lua = (ROOT.parent / "hypr" / "lua" / "glass.lua").read_text()
        # Only tables written inline in a preset call, so that a later
        # per-machine override cannot be mistaken for the base numbers.
        blocks = re.findall(
            r'hg\.preset\("(\w+)",\s*\{(?:(?!hg\.preset).)*?dark = \{(.*?)\}',
            lua, re.S)
        found = {name: {k: float(v) for k, v in
                        re.findall(r"(\w+)\s*=\s*([\d.]+)", body)}
                 for name, body in blocks}
        for surface, preset in (("window", "blackwall"),
                                ("panel", "blackwall_panel")):
            for key, value in backdrop_mod.GLASS[surface].items():
                assert found[preset][key] == pytest.approx(value), (preset, key)

    def test_kitty_base_opacity_matches_and_is_not_overridden(self):
        """colors.conf may raise the opacity only if it comes after kitty.conf's
        own setting; and setwall can only apply it with the dynamic option."""
        conf = (ROOT.parent / "kitty" / "kitty.conf").read_text()
        lines = [" ".join(line.split()) for line in conf.splitlines()]
        assert lines.index("background_opacity 0.40") < lines.index(
            "include colors.conf")
        assert "dynamic_background_opacity yes" in lines

    def test_only_a_bright_wallpaper_raises_the_opacity(self):
        bg = Colour.parse("#111211")
        assert surfaces(bg, seen("#606060", "#A0A0A0")).term_opacity == 0.40
        # A white patch: glass dims it, so little is needed; plain blur more.
        glass = surfaces(bg, seen("#808080", "#FFFFFF"))
        bright = surfaces(bg, seen("#FFFFFF", "#FFFFFF", "blur"))
        assert 0.40 < glass.term_opacity < 0.50 < bright.term_opacity < 1
        assert 0.55 < bright.bar_alpha < 1
        body = plain.kitty(build(make(*NASTY["all white"],
                                      backdrop=BACKDROPS["white, plain blur"])))
        written = re.search(r"^background_opacity ([\d.]+)$", body, re.M)
        assert float(written.group(1)) > 0.50

    def test_the_bar_only_answers_for_the_top_of_the_screen(self):
        bg, white = Colour.parse("#111211"), Colour.parse("#FFFFFF")
        dark_top = Backdrop(BLACK, white, "glass", top=BLACK)
        assert surfaces(bg, dark_top).bar_alpha == 0.55
        assert surfaces(bg, Backdrop(BLACK, white, "glass")).bar_alpha > 0.55

    def test_status_colours_survive_a_white_wallpaper(self):
        t = build(make(*NASTY["all white"],
                       backdrop=BACKDROPS["white, plain blur"]))
        s = repair(t.palette).surfaces
        for colour in (t.warn, t.bad, t.good):
            assert colour.contrast(s.bg) >= 4.5

    def test_no_wallpaper_means_bg_alone(self):
        s = surfaces(Colour.parse("#111211"), None)
        assert s.typical == s.brightest == s.bg

    @pytest.mark.skipif(shutil.which("magick") is None, reason="no ImageMagick")
    def test_measure_reads_an_image(self, tmp_path):
        image = tmp_path / "half.png"
        subprocess.run(["magick", "-size", "60x40", "xc:black", "-size",
                        "60x40", "xc:white", "+append", str(image)], check=True)
        found = backdrop_mod.measure(image, "glass")
        assert found.brightest.luminance > 0.9
        assert found.brightest.luminance > found.typical.luminance
        low = tmp_path / "bright-bottom.png"
        subprocess.run(["magick", "-size", "160x60", "xc:black", "-size",
                        "160x30", "xc:white", "-append", str(low)], check=True)
        found = backdrop_mod.measure(low, "glass")
        assert found.brightest.luminance > 0.9
        assert found.behind_bar.luminance < 0.05

    def test_an_unreadable_wallpaper_is_not_an_error(self, tmp_path):
        junk = tmp_path / "clip.mp4"
        junk.write_bytes(b"not an image")
        assert backdrop_mod.measure(junk) is None
        assert backdrop_mod.measure(tmp_path / "absent.png") is None


# -------------------------------------------------------------------- cli ----

def run(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "blackwall_theme", *args],
                          cwd=ROOT, capture_output=True, text=True, env=env)


class TestCli:
    def test_explain_reports_before_and_after(self, tmp_path):
        bg, fg, colours = NASTY["all pastel"]
        p = make(bg, fg, colours)
        f = tmp_path / "p.json"
        f.write_text(json.dumps({
            "background": bg, "foreground": fg,
            **{f"color{i}": c.hex6 for i, c in enumerate(p.ansi)}}))
        out = run("--explain", "--palette", str(f))
        assert out.returncode == 0, out.stderr
        assert "changed (" in out.stdout
        assert re.search(r"broken promises: [1-9]\d* before, 0 after",
                         out.stdout)

    def test_out_redirects_every_target(self, tmp_path):
        """The live config directories are symlinked into the repo, so trying
        a palette out has to be possible without writing to either."""
        home = tmp_path / "home"
        out = tmp_path / "out"
        env = {"HOME": str(home), "PATH": "/usr/bin:/bin",
               "XDG_CONFIG_HOME": str(home / ".config"),
               "XDG_CACHE_HOME": str(home / ".cache")}
        tracked = ROOT.parent / "kitty" / "colors.conf"
        before = tracked.stat().st_mtime_ns
        done = run("--out", str(out), "--quiet", env=env)
        assert done.returncode == 0, done.stderr
        assert (out / "kitty" / "colors.conf").is_file()
        assert (out / "eww" / "colors.scss").is_file()
        assert (out / "config" / "gtk-4.0" / "colors.css").is_file()
        assert tracked.stat().st_mtime_ns == before
        assert not (home / ".config").exists()

    def test_wallust_writes_only_the_palette(self):
        """Any other template would hand a program unchecked colours."""
        toml = (ROOT.parent / "wallust" / "wallust.toml").read_text()
        assert re.findall(r"^\[templates\.(\w+)\]", toml, re.M) == ["palette"]

    def test_setwall_keeps_raw_colours_off_the_terminals(self):
        body = (ROOT.parent / "scripts" / "setwall").read_text()
        code = [l for l in body.splitlines() if not l.lstrip().startswith("#")]
        runs = [l for l in code if "wallust run" in l]
        assert runs and all("--skip-sequences" in l for l in runs), runs


@pytest.mark.skipif(not (shutil.which("wallust") and shutil.which("magick")), reason="needs wallust and magick")
@pytest.mark.parametrize("colour", ["#fff6d8", "#7a0010", "#ffffff", "#000000", "#00ff80"])
def test_a_picture_of_one_colour_still_gets_a_palette(tmp_path, colour):
    from blackwall_theme.wallust import derive

    image = tmp_path / "flat.png"
    subprocess.run(["magick", "-size", "640x360", f"xc:{colour}", str(image)], check=True)
    assert derive(image)
