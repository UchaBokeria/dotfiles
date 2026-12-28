"""The blackwall design system.

Every surface in the rice - waybar, rofi, mako, eww, wlogout, GTK, Qt, kitty,
nvim, cava - draws its values from here and nowhere else. This file is the one
place a decision about the *look* of the rice is made.

The system was derived empirically on the ArchPilot widget and is documented in
docs/cheatsheet.md ("Theming" and "Liquid glass"). Four rules carry most of the
weight:

  1. Alpha lives on the background, never on a compositor opacity rule. A
     window-level opacity fades the text along with the fill, which is the one
     thing frosted glass never does.
  2. Rims are inset rings, not borders. A border is painted at the outer edge
     of a widget, exactly where the compositor's rounding clips it, so the
     hairline dies at each corner. An inset shadow is painted inside the clip
     and follows the radius the whole way round.
  3. Radius is a three-step scale plus a deliberate pill, and a surface the
     compositor rounds must use the same radius the compositor does.
  4. The surface you are acting on sits forward. Depth is carried by three
     shadow steps, not by colour.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from .color import BLACK, WHITE, Colour
from .palette import Palette
from .repair import (ACCENT_FALLBACK, BAR_ALPHA, PANEL_ALPHA, lift,  # noqa: F401
                     repair, usable_accent)

# --------------------------------------------------------------------------
# Fixed colours. These are deliberately NOT palette-derived: a warning has to
# read as a warning whatever the wallpaper is, and a wallpaper that happens to
# be red must not make every error message invisible.
# --------------------------------------------------------------------------
WARN = Colour.parse("#E4B363")
BAD = Colour.parse("#D2696A")
GOOD = Colour.parse("#7FB88A")
#: iOS system blue, mixed toward the palette accent for the informational role.
IOS_BLUE = Colour.parse("#5AC8FA")


@dataclass(frozen=True)
class Tokens:
    """Resolved design tokens. Colours are `Colour`; the rest are strings."""

    # ---- source palette, passed through --------------------------------
    palette: Palette
    bg: Colour
    fg: Colour
    accent: Colour
    #: kitty's background_opacity: 0.40 unless the wallpaper is too bright.
    term_opacity: str

    # ---- glass ---------------------------------------------------------
    #: Panels you read text in: rofi, eww, mako, the widget.
    glass_hi: Colour
    glass: Colour
    glass_lo: Colour
    #: The bar. Thinner, because perceived opacity scales with area - the same
    #: alpha that reads as frosted on a 900x560 panel reads as a solid black
    #: stripe on a 1890x62 one, with too little area for the blurred wallpaper
    #: underneath to register as texture.
    thin_hi: Colour
    thin: Colour
    thin_lo: Colour
    #: Full-screen scrims: wlogout, rofi's fullscreen launcher.
    scrim: Colour
    #: The tint hyprglass lays over everything it frosts. From the wallpaper,
    #: like every other colour, and faint on purpose: Apple's material is
    #: desaturated and low-contrast, and a strong tint is what turns glass into
    #: coloured plastic.
    glass_tint: Colour

    # ---- rim -----------------------------------------------------------
    rim: Colour
    rim_top: Colour
    rim_bottom: Colour
    edge: Colour

    # ---- surfaces inside a panel ---------------------------------------
    raised_hi: Colour
    raised_lo: Colour
    sunken: Colour
    sunken_deep: Colour
    hover: Colour

    # ---- text ----------------------------------------------------------
    muted: Colour
    faint: Colour
    on_accent: Colour

    # ---- accent family --------------------------------------------------
    accent_hi: Colour
    accent_lo: Colour
    accent_edge: Colour
    accent_deep: Colour
    link: Colour
    link_edge: Colour
    warn: Colour
    warn_hi: Colour
    warn_edge: Colour
    bad: Colour
    neg: Colour             # a button that takes something away: red, or white beside a red accent
    neg_lo: Colour
    neg_edge: Colour
    on_neg: Colour
    bad_hi: Colour
    bad_edge: Colour
    good: Colour

    # ---- geometry (strings; these are lengths, not colours) -------------
    r_window: str
    r_lg: str
    r_md: str
    r_sm: str
    r_pill: str

    # ---- spacing (strings) ------------------------------------------------
    #: One scale for every gap in the rice. Before it existed each surface
    #: picked its own - eww alone used twelve different box spacings - and the
    #: panels drifted a few pixels apart from each other everywhere.
    s_xs: str       # between rows of a list
    s_sm: str       # between chips, icon to label
    s_md: str       # inside small controls
    s_lg: str       # between sections of a panel, inside a card
    s_xl: str       # a panel's own padding
    gutter: str     # screen edge to panel; equals Hyprland's gaps_out
    pad_row: str    # a list row
    pad_field: str  # a search or text field

    # ---- depth ----------------------------------------------------------
    lift_soft: str
    lift: str
    lift_high: str
    drop: str

    # ---- type ------------------------------------------------------------
    font_ui: str
    font_mono: str
    font_icon: str
    text_scale: float
    t_xs: str
    t_sm: str
    t_md: str
    t_lg: str
    t_xl: str

    # ---- motion ----------------------------------------------------------
    ease: str
    quick: str
    normal: str
    slow: str

    # ---- composites -------------------------------------------------------

    def ring(self, lift: str | None = None) -> str:
        """The standard glass box-shadow: inset hairline, specular top, drop.

        Emitted as one string so every surface in the rice spells the rim the
        same way, and so the inset-before-outset ordering cannot drift.
        """
        parts = [
            f"inset 0 0 0 1px {self.rim.css}",
            f"inset 0 1px 0 {self.rim_top.css}",
        ]
        if lift:
            parts.append(lift)
        return ",\n    ".join(parts)

    def gradient(self, angle: str = "158deg", thin: bool = False) -> str:
        """The three-stop glass fill, lit from the top-left."""
        hi, mid, lo = (
            (self.thin_hi, self.thin, self.thin_lo)
            if thin
            else (self.glass_hi, self.glass, self.glass_lo)
        )
        return (
            f"linear-gradient({angle}, {hi.css} 0%, "
            f"{mid.css} 45%, {lo.css} 100%)"
        )

    def size(self, pixels: float) -> str:
        """A length that follows the chosen text size, for surfaces that need their own."""
        return f"{pixels * self.text_scale:.4g}px"


def chosen_text() -> dict:
    """Family and size of the text, from Settings, Look. 100 is as designed."""
    kept = Path(os.environ.get("BW_SETTINGS_DIR") or Path.home() / ".local/state/blackwall") / "settings.json"
    try:
        text = json.loads(kept.read_text()).get("text", {})
    except (OSError, ValueError, AttributeError):
        text = {}
    family = str(text.get("family") or "Inter").replace('"', "").replace(";", "").replace("}", "")
    try:
        size = min(140, max(80, int(text.get("size", 100))))
    except (TypeError, ValueError):
        size = 100
    return {"family": family, "size": size}


def _dim(fg: Colour, percent: int, backgrounds, floor: float) -> Colour:
    """`fg` at `percent`, made more opaque if that would be too faint to read."""
    while percent < 100 and any(
            fg.alpha(percent).over(backgrounds[0]).contrast(back) < floor
            for back in backgrounds):
        percent += 1
    return fg.alpha(percent)


def build(palette: Palette) -> Tokens:
    # Wallpaper palettes carry no contrast guarantee - a washed-out photo can
    # hand back a foreground a shade off its own background. repair() fixes the
    # whole palette here, once, so every surface gets the same corrected one.
    fixed = repair(palette)
    text = chosen_text()

    def px(size: float) -> str:
        return f"{size * text['size'] / 100:.4g}px"

    palette, s = fixed.palette, fixed.surfaces
    bg, fg = palette.bg, palette.fg
    accent = usable_accent(palette.accent, bg, palette.own_accent)
    link = lift(accent.mix(IOS_BLUE, 0.72), s.normal())
    # The status colours keep their hue and only lighten, and only if a bright
    # wallpaper behind the terminal would otherwise swallow them.
    status = ((bg, 4.5), (s.brightest, 3.0))
    warn, bad, good = (lift(c, status) for c in (WARN, BAD, GOOD))
    # Muted and faint are fg made see-through; measured on bg and on a panel.
    muted = _dim(fg, 74, (bg, s.panel), 4.5)
    faint = _dim(fg, 52, (bg, s.panel), 3.0)
    # The bar and the panels get more opaque only on a very bright wallpaper.
    thin_up = round((s.bar_alpha - BAR_ALPHA) * 100)
    glass_up = round((s.panel_alpha - PANEL_ALPHA) * 100)

    # Two reds side by side say nothing. Rust still counts as red (25 degrees from it), orange does not.
    apart = abs((accent.oklch[2] - bad.oklch[2] + 180) % 360 - 180)
    neg = fg if accent.chroma > 0.15 and apart < 30 else bad

    return Tokens(
        palette=palette,
        bg=bg,
        fg=fg,
        accent=accent,
        term_opacity=f"{s.term_opacity:.2f}",

        # Tuned against a busy wallpaper. 82/78/82 read as painted-on rather
        # than glass; 62/56/64 looked right but lost the footer text entirely.
        glass_hi=bg.mix(fg, 0.13).alpha(72 + glass_up),
        glass=bg.alpha(68 + glass_up),
        glass_lo=bg.darken(0.30).alpha(74 + glass_up),
        glass_tint=bg.mix(accent, 0.12).alpha(14),
        thin_hi=bg.mix(fg, 0.16).alpha(58 + thin_up),
        thin=bg.alpha(55 + thin_up),
        thin_lo=bg.darken(0.30).alpha(60 + thin_up),
        scrim=BLACK.alpha(45),

        rim=WHITE.alpha(16),
        rim_top=WHITE.alpha(20),
        rim_bottom=BLACK.alpha(26),
        edge=fg.alpha(13),

        raised_hi=fg.alpha(11),
        raised_lo=fg.alpha(5),
        sunken=BLACK.alpha(22),
        sunken_deep=BLACK.alpha(34),
        hover=fg.alpha(9),

        muted=muted,
        faint=faint,
        # Text sitting on a filled accent. Whichever of the palette's own two
        # poles reads better there, so a pale accent gets dark text.
        on_accent=(bg if bg.contrast(accent) >= fg.contrast(accent) else fg),

        accent_hi=accent.alpha(30),
        accent_lo=accent.alpha(16),
        accent_edge=accent.alpha(48),
        accent_deep=accent.mix(bg, 0.35),
        link=link,
        link_edge=link.alpha(55),
        warn=warn,
        warn_hi=warn.alpha(22),
        warn_edge=warn.alpha(45),
        bad=bad,
        bad_hi=bad.alpha(20),
        bad_edge=bad.alpha(45),
        neg=neg,
        neg_lo=neg.alpha(14),
        neg_edge=neg.alpha(38),
        on_neg=(bg if bg.contrast(neg) >= WHITE.contrast(neg) else WHITE),
        good=good,

        # Three steps and a pill. The rice had twelve ad-hoc radii before this
        # (7 8 9 10 12 14 15 16 20 28 100% 999); these five replace all of them.
        # r_window must equal the compositor's `rounding` for any real window.
        r_window="22px",
        r_lg="18px",   # panes: panels, popups, list containers
        r_md="12px",   # controls: chips, buttons, list rows, bar modules
        r_sm="8px",    # small marks: close buttons, key hints, scrollbars
        r_pill="999px",

        # The majority value each role already had, so adopting the scale moves
        # most surfaces by a pixel or two rather than redesigning them. 20 is
        # the gutter because it is gaps_out: a panel then lines up with the
        # edge of the windows beside it.
        s_xs="4px",
        s_sm="6px",
        s_md="8px",
        s_lg="12px",
        s_xl="18px",
        gutter="20px",
        pad_row="9px 12px",
        pad_field="10px 13px",

        lift_soft="0 1px 3px rgba(0, 0, 0, 0.18)",
        lift="0 4px 14px rgba(0, 0, 0, 0.28)",
        lift_high="0 10px 30px rgba(0, 0, 0, 0.38)",
        drop="0 30px 80px rgba(0, 0, 0, 0.55)",

        # Inter is the closest free analogue to SF Pro and is what this rice
        # is designed against (`pacman -S inter-font`). Noto Sans sits behind
        # it because it is always present: an earlier stack fell through to
        # JetBrainsMono, so every panel was quietly set in a monospace face.
        #
        # The nerd font stays in the stack for body text so that a stray glyph
        # in a label does not land on the colour emoji font.
        #
        # It is NOT enough on its own, though: Pango resolves a family list to
        # a single font description and then falls back through fontconfig for
        # missing glyphs, not through the remaining families here. A Nerd Font
        # in fourth place is therefore never consulted for a Private Use Area
        # codepoint. Anything that renders an icon must set `font_icon`
        # explicitly on that element - see waybar's icon rules and eww's
        # .vol-icon.
        font_ui=f'"{text["family"]}", "Inter", "Noto Sans", '
                '"JetBrainsMono Nerd Font", "Symbols Nerd Font", sans-serif',
        font_mono='"JetBrainsMono Nerd Font", "MesloLGS Nerd Font", '
                  '"MesloLGS NF", monospace',
        # Symbols Nerd Font, alone and first. Measured, not assumed: rendering
        # U+F036C through every installed Nerd Font with PIL draws a microphone
        # in all of them, but asking GTK for "JetBrainsMono Nerd Font" draws a
        # completely different symbol, while "Symbols Nerd Font" and
        # "JetBrainsMono Nerd Font Mono" both draw the right one. The cause is
        # not understood; the behaviour is reproducible. Prefer the family that
        # works, and keep it a single name - a comma list only makes it harder
        # to tell which member actually answered.
        font_icon='"Symbols Nerd Font"',
        text_scale=text["size"] / 100,
        t_xs=px(12),
        t_sm=px(13),
        t_md=px(14),
        t_lg=px(16),
        t_xl=px(24),

        ease="cubic-bezier(0.32, 0.72, 0, 1)",  # iOS-ish: quick out, long settle
        quick="150ms",
        normal="220ms",
        slow="320ms",
    )
