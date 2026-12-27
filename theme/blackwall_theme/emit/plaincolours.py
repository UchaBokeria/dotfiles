"""The two short colour files that wallust used to write itself.

wallust's templates copy its raw palette, so anything reading those files got
colours that nothing had checked: eww/colors.scss feeds archpilot's picker and
the adi1090x launchers' shared/colors.rasi, and rofi/colors/wallust.rasi is
imported by the type-6 and type-7 launchers. They keep their names and shapes
and now come from the tokens.
"""

from __future__ import annotations

from ..tokens import Tokens
from . import header


def eww_colours(tokens: Tokens) -> str:
    """eww/colors.scss - the bare bg/fg/accent triple."""
    t = tokens
    return header(tokens=tokens) + f"""
$bg: {t.bg.hex6};
$fg: {t.fg.hex6};
$accent: {t.accent.hex6};
"""


def rofi_colours(tokens: Tokens) -> str:
    """rofi/colors/wallust.rasi - the six names the adi1090x layouts use."""
    t = tokens
    p = t.palette
    return header(tokens=tokens) + f"""
* {{
    background:     {t.bg.hex6};
    background-alt: {t.accent.hex6};
    foreground:     {t.fg.hex6};
    selected:       {p[2].hex6};
    active:         {p[3].hex6};
    urgent:         {p[4].hex6};
}}
"""
