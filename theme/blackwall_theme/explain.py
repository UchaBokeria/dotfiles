"""`blackwall-theme --explain`: what a wallpaper does to readability."""

from __future__ import annotations

from dataclasses import replace

from .palette import Palette
from .repair import (SLOT_NAMES, broken, repair, surfaces, usable_accent)
from .tokens import build


def unrepaired(palette: Palette) -> Palette:
    """What reached the screen before repair.py existed: wallust's colours at
    the standard opacities, with only the foreground and accent corrected."""
    bg = palette.bg.opaque()
    return replace(
        palette,
        foreground=palette.fg.opaque().readable_on(bg, 7.0),
        accent_colour=usable_accent(palette.accent.opaque(), bg),
    )


def explain(palette: Palette) -> str:
    fixed = repair(palette)
    original = palette
    palette = unrepaired(palette)
    raw = surfaces(palette.bg.opaque(), palette.backdrop, adjust=False)
    new = fixed.surfaces
    raw_broken = broken(palette, raw)
    new_broken = broken(fixed.palette, new)
    back = palette.backdrop
    lines = [f"palette: {palette.source}"]
    if back is None:
        lines.append("wallpaper: unknown - contrast is against bg only")
    else:
        lines.append(f"wallpaper: {back.source}  (drawn with {back.material})")
    lines.append(f"kitty opacity {raw.term_opacity:.2f} -> {new.term_opacity:.2f}"
                 f"   bar {raw.bar_alpha:.2f} -> {new.bar_alpha:.2f}"
                 f"   panels {raw.panel_alpha:.2f} -> {new.panel_alpha:.2f}")
    lines.append("")
    lines.append(f"{'':<16}{'before':<9}{'on bg':>7}{'drawn':>7}"
                 f"   {'after':<9}{'on bg':>7}{'drawn':>7}  needs")

    def row(role, a, b, needs):
        lines.append(
            f"{role:<16}{a.hex6:<9}{a.contrast(raw.bg):>7.1f}"
            f"{a.contrast(raw.brightest):>7.1f}   {b.hex6:<9}"
            f"{b.contrast(new.bg):>7.1f}{b.contrast(new.brightest):>7.1f}"
            f"  {needs}")

    lines.append(f"{'background':<16}{raw.bg.hex6:<23}   {new.bg.hex6}")
    lines.append(f"{'brightest behind':<16}{raw.brightest.hex6:<23}"
                 f"   {new.brightest.hex6}")
    p, q = palette, fixed.palette
    row("foreground", p.fg, q.fg, "7")
    for i in range(1, 7):
        row(f"color{i} {SLOT_NAMES[i]}", p[i], q[i], "4.5 / 3.5")
    row("color7 white", p[7], q[7], "7")
    row("color8 dim", p[8], q[8], "3")
    row("accent", p.accent, q.accent, "4.5 / 3.5")
    tokens = build(original)
    for role, percent, token, needs in (("muted", 66, tokens.muted, "4.5"),
                                        ("faint", 40, tokens.faint, "3")):
        row(role, p.fg.alpha(percent).over(raw.bg), token.over(new.bg), needs)
    lines.append('"drawn" is the terminal in front of the brightest patch.')

    lines.append("")
    if fixed.changes:
        lines.append(f"changed ({len(fixed.changes)}):")
        lines += [f"  {c.role:<22}{c.before.hex6} -> {c.after.hex6}  {c.why}"
                  for c in fixed.changes]
    else:
        lines.append("changed: nothing - the palette is used as wallust made it")
    lines.append("")
    lines.append(f"broken promises: {len(raw_broken)} before,"
                 f" {len(new_broken)} after")
    lines += [f"  before  {item}" for item in raw_broken]
    lines += [f"  after   {item}" for item in new_broken]
    return "\n".join(lines)
