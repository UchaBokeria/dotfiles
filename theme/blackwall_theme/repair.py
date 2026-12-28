"""Make any wallpaper's palette safe to read.

wallust promises nothing: a pale photograph gives pale everything, a grey one
gives sixteen greys, a neon one gives sixteen shades of one hue. This takes
whatever it produced and returns a palette that keeps these promises:

  * main text (foreground, white 7/15)      7:1
  * the terminal's normal colours           4.5:1
  * deliberately dim text (colour 8, cursor) 3:1
  * the background is dark, keeping a hint of its own hue
  * red, green and yellow can be told apart and still mean what they mean

Contrast is measured on the colour `bg` and on what a translucent terminal
really draws (see backdrop.py): in front of the typical part of the wallpaper
and of its brightest patch too, where the normal colours may drop to 4.25:1 and
3.5:1. The foreground is also held to 7:1 on the bar. When the brightest patch
is so bright that no colour could manage that, the surface is made more opaque
instead of the colours paler.

A palette that already keeps the promises comes back unchanged. Where it does
not, lightness moves first, chroma second and hue last, all in OKLCH.

Colour 0 is ANSI "black", which programs use as a fill behind other colours, so
it is kept dark: visible on the background, with light text readable on it.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from .backdrop import Backdrop
from .color import Colour
from .palette import Palette

TEXT, NORMAL, DIM = 7.0, 4.5, 3.0
#: What a normal colour may drop to in front of the wallpaper: its typical part
#: (the backdrop is an estimate, so a few hundredths are not worth moving a
#: colour for) and its brightest 1%.
NORMAL_TYPICAL, NORMAL_BRIGHTEST = 4.25, 3.5

#: A background lighter than this (OKLab) is replaced; `_DARK_L` is what it
#: becomes. `_DARK_C` caps how much colour it keeps.
BG_MAX_L, _DARK_L, _DARK_C = 0.23, 0.19, 0.035

#: kitty's `background_opacity` (kitty/kitty.conf) and the alpha of the bar and
#: panel fills in tokens.py - the values used unless the wallpaper is too bright.
TERM_OPACITY, BAR_ALPHA, PANEL_ALPHA = 0.40, 0.55, 0.68
#: The brightest a surface may end up (relative luminance) before it is made
#: more opaque. A terminal needs room for coloured text; panels mostly hold
#: white, and the bar only that (0.09 is what white needs for 7:1).
_TERM_CEILING, _PANEL_CEILING, _BAR_CEILING = 0.06, 0.08, 0.09

#: Used when the wallpaper cannot supply a usable accent of its own.
ACCENT_FALLBACK = Colour.parse("#6397E2")

SLOT_NAMES = ("black", "red", "green", "yellow", "blue", "magenta", "cyan",
              "white")
#: Canonical OKLCH hue per ANSI slot, and the window in which a colour still
#: reads as that name. A window may wrap past 360.
_HUE = {1: 25, 2: 145, 3: 90, 4: 255, 5: 330, 6: 200}
_WINDOW = {1: (355, 60), 2: (105, 180), 3: (65, 112), 4: (215, 290),
           5: (290, 355), 6: (180, 235)}
#: Below this chroma a colour is grey as far as naming it goes.
_HUED = 0.05
#: The least chroma a repaired red, green or yellow is given.
_SIGNAL = 0.12
#: Two of the six hues closer than this (OKLab) are hard to tell apart.
APART = 0.045
_MAX_L = {1: 0.84}


def usable_accent(accent: Colour, bg: Colour, own: bool = False) -> Colour:
    """Guarantee the accent is actually visible against the background.

    An accent has exactly one job: to be obviously different from everything
    around it. A greyscale wallpaper cannot supply one - arch-logo-dark.png is
    48 shades of near-identical grey and yields rgb(37, 37, 37) against a
    background of rgb(31, 31, 31), a contrast ratio of 1.05. Every selected
    state in the rice - the calendar's current day, an enabled toggle, the
    active workspace - rendered invisible.

    The two failures need different repairs. Chroma cannot be invented from
    grey, so a colourless accent is replaced outright. An accent that does have
    a hue but sits too close to the background is brightened instead - keeping
    the wallpaper's colour is the whole point of deriving from it, and only the
    lightness was wrong. An accent the owner chose may be grey on purpose.
    """
    if accent.chroma < 0.10 and not own:
        return ACCENT_FALLBACK.readable_on(bg, 3.0)
    if accent.contrast(bg) < 1.6:
        return accent.readable_on(bg, 1.6)
    return accent


@dataclass(frozen=True)
class Surfaces:
    """The backgrounds text is measured against, and how opaque they are."""

    bg: Colour
    #: A terminal in front of the typical and the brightest part of the
    #: wallpaper; both equal `bg` when the wallpaper is unknown.
    typical: Colour
    brightest: Colour
    bar: Colour
    panel: Colour
    term_opacity: float = TERM_OPACITY
    bar_alpha: float = BAR_ALPHA
    panel_alpha: float = PANEL_ALPHA

    def text(self) -> tuple:
        return ((self.bg, TEXT), (self.typical, TEXT), (self.brightest, TEXT))

    def foreground(self) -> tuple:
        """Terminal text, and the only text role that is also on the bar."""
        return (*self.text(), (self.bar, TEXT))

    def normal(self) -> tuple:
        return ((self.bg, NORMAL), (self.typical, NORMAL_TYPICAL),
                (self.brightest, NORMAL_BRIGHTEST))

    def dim(self) -> tuple:
        return ((self.bg, DIM), (self.typical, DIM), (self.brightest, DIM))


def _cover(bg: Colour, under: Colour, base: float, ceiling: float) -> float:
    """The smallest opacity, from `base` up, that keeps the surface dark."""
    opacity = base
    while (opacity < 1.0
           and bg.alpha(opacity * 100).over(under).luminance > ceiling):
        opacity = round(min(1.0, opacity + 0.01), 2)
    return opacity


def surfaces(bg: Colour, backdrop: Backdrop | None,
             adjust: bool = True) -> Surfaces:
    """`adjust=False` keeps the standard opacities, to show what they give."""
    if backdrop is None:
        return Surfaces(bg, bg, bg, bg, bg)

    def shown(opacity: float, under: Colour) -> Colour:
        return bg.alpha(opacity * 100).over(under)

    term_bright = backdrop.behind(backdrop.brightest, "window")
    bar_bright = backdrop.behind(backdrop.behind_bar, "bar")
    panel_bright = backdrop.behind(backdrop.brightest, "panel")
    cover = _cover if adjust else (lambda _bg, _under, base, _ceiling: base)
    term = cover(bg, term_bright, TERM_OPACITY, _TERM_CEILING)
    bar = cover(bg, bar_bright, BAR_ALPHA, _BAR_CEILING)
    panel = cover(bg, panel_bright, PANEL_ALPHA, _PANEL_CEILING)
    return Surfaces(
        bg=bg,
        typical=shown(term, backdrop.behind(backdrop.typical, "window")),
        brightest=shown(term, term_bright),
        bar=shown(bar, bar_bright),
        panel=shown(panel, panel_bright),
        term_opacity=term, bar_alpha=bar, panel_alpha=panel,
    )


def dark_background(bg: Colour) -> Colour:
    light, chroma, hue = bg.oklch
    if light <= BG_MAX_L and chroma <= 0.06:
        return bg
    return Colour.from_oklch(min(light, _DARK_L), min(chroma, _DARK_C), hue)


def passes(colour: Colour, checks: tuple) -> bool:
    return all(colour.contrast(back) >= floor for back, floor in checks)


def lift(colour: Colour, checks: tuple) -> Colour:
    """The least lighter version of `colour` that clears every check."""
    if passes(colour, checks):
        return colour
    light, chroma, hue = colour.oklch
    low, high = light, 1.0
    for _ in range(20):
        mid = (low + high) / 2
        if passes(Colour.from_oklch(mid, chroma, hue), checks):
            high = mid
        else:
            low = mid
    return Colour.from_oklch(high, chroma, hue)


def _in_window(hue: float, slot: int) -> bool:
    start, end = _WINDOW[slot]
    return (hue - start) % 360 <= (end - start) % 360


def reads_as(colour: Colour, slot: int) -> bool:
    """Is this colour recognisably the hue of ANSI slot `slot` (1-6)?"""
    _, chroma, hue = colour.oklch
    return chroma >= _HUED and _in_window(hue, slot)


def hue_count(colours) -> int:
    """How many clearly different hues there are among `colours`."""
    seen: list[float] = []
    for colour in colours:
        _, chroma, hue = colour.oklch
        if chroma >= 0.035 and all(_apart_deg(hue, h) > 35 for h in seen):
            seen.append(hue)
    return len(seen)


def _apart_deg(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def _keep_hue(colour: Colour, slot: int, rich: bool, readable: bool) -> bool:
    """May this slot keep the wallpaper's colour?

    A palette with three or more real hues is left alone except where it would
    mislead: red and green must read as such, and yellow must not be some other
    colour (a neutral yellow is merely quiet, and stays if it is readable). A
    palette poorer than that has every slot checked, and the missing hues are
    made.
    """
    if not rich:
        return reads_as(colour, slot)
    if slot in (1, 2):
        return reads_as(colour, slot)
    if slot == 3:
        return (reads_as(colour, slot)
                or (colour.oklch[1] < _HUED and readable))
    return True


class _Synth:
    """Makes a missing hue that still belongs to this wallpaper."""

    def __init__(self, originals, accent: Colour) -> None:
        lights = sorted(c.oklch[0] for c in originals if c.oklch[1] >= _HUED)
        middle = lights[len(lights) // 2] if lights else 0.74
        self.light = max(0.70, min(0.80, middle))
        _, chroma, hue = accent.oklch
        self.chroma = max(0.11, min(0.15, chroma))
        self.accent_hue = hue if chroma >= 0.035 else None

    def hue(self, slot: int) -> float:
        """The canonical hue, leaning a little toward the accent."""
        base = _HUE[slot]
        if self.accent_hue is None:
            return base
        lean = (self.accent_hue - base + 180) % 360 - 180
        return (base + max(-10.0, min(10.0, lean))) % 360

    def make(self, slot: int) -> Colour:
        return Colour.from_oklch(self.light, self.chroma, self.hue(slot))


def _separate(colour: Colour, slot: int, taken: list[Colour],
              checks: tuple, synth: _Synth) -> Colour:
    """Move `colour` until it is distinct from everything in `taken`."""

    def fine(c: Colour) -> bool:
        return passes(c, checks) and all(c.distance(o) >= APART for o in taken)

    if fine(colour):
        return colour
    light, chroma, hue = colour.oklch
    top = _MAX_L.get(slot, 0.92)
    steps = (0.0, 0.05, -0.05, 0.10, -0.10, 0.15)
    # Lightness first, then chroma, then hue - each loop outside the last.
    bases = [(chroma, hue)]
    if chroma >= _HUED:
        bases += [(chroma * 1.4, hue), (chroma * 0.65, hue)]
        bases += [(chroma, hue + d) for d in (12, -12, 24, -24)
                  if _in_window((hue + d) % 360, slot)]
    bases += [(synth.chroma, synth.hue(slot) + d) for d in (0, 15, -15)]
    for c, h in bases:
        for step in steps:
            new_light = light + step
            if new_light > max(top, light):
                continue
            candidate = Colour.from_oklch(new_light, c, h % 360)
            if fine(candidate) and (c < _HUED or reads_as(candidate, slot)):
                return candidate
    return colour


@dataclass(frozen=True)
class Change:
    role: str
    before: Colour
    after: Colour
    why: str


@dataclass(frozen=True)
class Repair:
    palette: Palette
    surfaces: Surfaces
    changes: tuple[Change, ...]


def repair(palette: Palette) -> Repair:
    """The palette with every promise kept, and a list of what that took."""
    changes: list[Change] = []

    def note(role: str, before: Colour, after: Colour, why: str) -> Colour:
        if after != before:
            changes.append(Change(role, before, after, why))
        return after

    raw_bg = palette.bg.opaque()
    bg = note("background", raw_bg, dark_background(raw_bg), "too light")
    s = surfaces(bg, palette.backdrop)

    raw_fg = palette.fg.opaque()
    fg = lift(raw_fg, s.foreground())
    if fg != raw_fg:
        light, chroma, hue = fg.oklch
        fg = lift(Colour.from_oklch(light, min(chroma, 0.06), hue),
                  s.foreground())
    fg = note("foreground", raw_fg, fg, "main text below 7:1")

    raw = [c.opaque() for c in palette.ansi]
    ansi = list(raw)

    raw_accent = palette.accent.opaque()
    accent = note("accent", raw_accent,
                  lift(usable_accent(raw_accent, bg, palette.own_accent), s.normal()),
                  "accent grey or hard to read")

    rich = hue_count(raw[1:7]) >= 3
    synth = _Synth(raw[1:7] + [accent], accent)

    def hue_slot(index: int, slot: int, taken: list[Colour]) -> None:
        name = SLOT_NAMES[slot]
        colour, why = raw[index], "hard to read"
        if index in palette.own_slots:
            ansi[index] = note(f"color{index} {name}", colour, lift(colour, s.normal()), why)
            taken.append(ansi[index])
            return
        if not _keep_hue(colour, slot, rich, passes(colour, s.normal())):
            colour, why = synth.make(slot), f"did not read as {name}"
        colour = lift(colour, s.normal())
        light, chroma, hue = colour.oklch
        # A red, green or yellow is a signal: once it is being changed anyway,
        # give it enough colour not to pass for ordinary text.
        if slot <= 3 and colour != raw[index] and _HUED <= chroma < _SIGNAL:
            colour = lift(Colour.from_oklch(light, _SIGNAL, hue), s.normal())
        against = taken + ([fg] if slot <= 3 else [])
        apart = _separate(colour, slot, against, s.normal(), synth)
        if apart != colour and why == "hard to read":
            why = "too close to another colour"
        ansi[index] = note(f"color{index} {name}", raw[index], apart, why)
        taken.append(ansi[index])

    normal: list[Colour] = []
    bright: list[Colour] = []
    for slot in range(1, 7):
        hue_slot(slot, slot, normal)
        if raw[slot + 8] == raw[slot]:
            # wallust repeats the normal colours as the bright ones.
            ansi[slot + 8] = note(f"color{slot + 8} bright {SLOT_NAMES[slot]}",
                                  raw[slot + 8], ansi[slot],
                                  f"follows color{slot}")
            bright.append(ansi[slot])
        else:
            hue_slot(slot + 8, slot, bright)

    for index in (7, 15):
        ansi[index] = note(f"color{index} white", raw[index],
                           lift(raw[index], s.text()), "main text below 7:1")
    ansi[8] = note("color8 dim", raw[8], lift(raw[8], s.dim()),
                   "dim text below 3:1")
    ansi[0] = note("color0 black", raw[0], _black(raw[0], bg, fg),
                   "black must show on bg and carry light text")
    raw_cursor = palette.cursor.opaque()
    cursor = note("cursor", raw_cursor, lift(raw_cursor, s.dim()),
                  "cursor below 3:1")

    repaired = replace(palette, background=bg, foreground=fg, cursor=cursor,
                       ansi=tuple(ansi), accent_colour=accent)
    return Repair(repaired, s, tuple(changes))


def _black(colour: Colour, bg: Colour, fg: Colour) -> Colour:
    if colour.contrast(bg) >= 1.2 and fg.contrast(colour) >= 4.5:
        return colour
    _, chroma, hue = colour.oklch
    chroma = min(chroma, 0.04)
    # The darkest step above the background that is still visible on it.
    light = bg.oklch[0]
    while light < 0.6:
        light += 0.01
        candidate = Colour.from_oklch(light, chroma, hue)
        if candidate.luminance > bg.luminance and candidate.contrast(bg) >= 1.35:
            return candidate
    return colour


def broken(palette: Palette, s: Surfaces) -> list[str]:
    """Every promise `palette` fails on these surfaces, in plain words."""
    out: list[str] = []
    names = {id(s.bg): "bg", id(s.typical): "the terminal",
             id(s.brightest): "the brightest patch", id(s.bar): "the bar"}

    def check(role: str, colour: Colour, checks: tuple) -> None:
        for back, floor in checks:
            got = colour.contrast(back)
            if got < floor:
                out.append(f"{role}: {got:.1f}:1 on {names[id(back)]},"
                           f" needs {floor:g}")
                return

    if palette.bg.oklch[0] > BG_MAX_L + 0.005:
        out.append("background: not dark")
    check("foreground", palette.fg, s.foreground())
    for i in (1, 2, 3, 4, 5, 6, 9, 10, 11, 12, 13, 14):
        check(f"color{i}", palette[i], s.normal())
    check("color7", palette[7], s.text())
    check("color15", palette[15], s.text())
    check("color8", palette[8], s.dim())
    check("accent", palette.accent, s.normal())
    for slot in (1, 2):
        if not reads_as(palette[slot], slot):
            out.append(f"color{slot}: does not read as {SLOT_NAMES[slot]}")
    if palette[3].oklch[1] >= _HUED and not reads_as(palette[3], 3):
        out.append("color3: does not read as yellow")
    for i in range(1, 7):
        for j in range(i + 1, 7):
            if palette[i].distance(palette[j]) < APART:
                out.append(f"color{i} and color{j}: look the same")
    return out
