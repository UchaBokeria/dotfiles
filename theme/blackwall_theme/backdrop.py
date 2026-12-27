"""What is really behind the text.

Nothing translucent in this rice is drawn on `bg`. kitty paints it at 40% over
glass over the wallpaper, so the background a letter sits on is a mix of the
two, and a bright wallpaper makes it a good deal lighter than `bg` alone. This
module measures the wallpaper and predicts that mix, so that repair.py can hold
contrast promises against what is on screen rather than against a colour that
never appears there.

The wallpaper is read with ImageMagick (already installed for blackwall-shot),
so the package stays pure stdlib.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .color import Colour

#: The compositor treatment behind each kind of surface, when hyprglass draws
#: it. Copied from hypr/lua/glass.lua (presets `blackwall` and
#: `blackwall_panel`); test_theme.py fails if the two drift apart.
GLASS = {
    "window": {"brightness": 0.86, "contrast": 1.15, "saturation": 0.88,
               "adaptive_dim": 0.50},
    "panel": {"brightness": 0.78, "contrast": 1.05, "saturation": 0.80,
              "adaptive_dim": 0.62},
}
#: Hyprland's own blur, which is all there is without the plugin. Its default
#: `decoration:blur:brightness`; settings.lua does not override it.
BLUR_BRIGHTNESS = 0.8172

SO = Path.home() / ".local/share/blackwall/hyprglass/hyprglass.so"

#: The wallpaper is measured as a 16:9 screen shows it, at a tenth of the
#: size; the bar (waybar/config: top, 7 + 52 of 1080 pixels) covers the first
#: `_BAR_ROWS` rows of that.
_WIDTH, _HEIGHT, _BAR_ROWS = 192, 108, 7


@dataclass(frozen=True)
class Backdrop:
    """The wallpaper after blurring: its median and its brightest regions."""

    typical: Colour
    brightest: Colour
    #: "glass" (hyprglass) or "blur" (the compositor's own).
    material: str = "glass"
    source: str = "given"
    #: The brightest region behind the bar, which only ever covers the top.
    top: Colour | None = None

    @property
    def behind_bar(self) -> Colour:
        return self.top or self.brightest

    def behind(self, colour: Colour, surface: str = "window") -> Colour:
        """`colour` as the compositor shows it under a `surface`.

        `surface` is "window" or "panel" (glass when the plugin is there) or
        "bar", which is always plain blur - hypr/lua/glass.lua leaves waybar out.
        """
        channels = [colour.r / 255, colour.g / 255, colour.b / 255]
        if self.material != "glass" or surface == "bar":
            out = [c * BLUR_BRIGHTNESS for c in channels]
        else:
            out = _glass(channels, GLASS[surface])
        return Colour(*(max(0, min(255, round(c * 255))) for c in out))


def _glass(channels: list[float], tone: dict) -> list[float]:
    """The colour part of hyprglass's fragment shader (Shaders.hpp).

    Its tint is left out: it is a dark colour, so ignoring it errs on the side
    of a brighter backdrop.
    """
    luma = (0.2126 * channels[0] + 0.7152 * channels[1]
            + 0.0722 * channels[2])
    t = max(0.0, min(1.0, (luma - 0.25) / 0.30))
    curve = t * t * (3 - 2 * t)
    dim = tone["brightness"] * (1 - tone["adaptive_dim"] * curve)
    out = []
    for c in channels:
        c = (luma + (c - luma) * tone["saturation"]) * dim
        out.append(max(0.0, min(1.0, 0.5 + (c - 0.5) * tone["contrast"])))
    return out


def material() -> str:
    """Which compositor treatment is on screen: "glass" or "blur".

    `BLACKWALL_BACKDROP` overrides. Inside a session the loaded plugin list is
    the truth - the .so can be present and still fail to load after a Hyprland
    or library update. Outside one, the file is all there is to go on.
    """
    forced = os.environ.get("BLACKWALL_BACKDROP")
    if forced in ("glass", "blur"):
        return forced
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        try:
            out = subprocess.run(["hyprctl", "plugin", "list"],
                                 capture_output=True, text=True, timeout=2)
            if out.returncode == 0:
                return "glass" if "hyprglass" in out.stdout else "blur"
        except (OSError, subprocess.SubprocessError):
            pass
    return "glass" if SO.is_file() else "blur"


def measure(image: Path, how: str | None = None) -> Backdrop | None:
    """Read a wallpaper. None when it cannot be read (a video, no magick)."""
    if shutil.which("magick") is None or not image.is_file():
        return None
    size = f"{_WIDTH}x{_HEIGHT}"
    try:
        # A small copy blurred by 3px stands in for the compositor's blur on
        # the screen-sized image; `[0]` takes the first frame of a gif. The
        # size hint lets the JPEG decoder skip most of the work.
        raw = subprocess.run(
            ["magick", "-define", "jpeg:size=384x384", f"{image}[0]",
             "-thumbnail", f"{size}^", "-gravity", "center", "-extent", size,
             "-blur", "0x3", "-colorspace", "sRGB", "-type", "TrueColor",
             "-depth", "8", "ppm:-"],
            capture_output=True, check=True, timeout=20,
        ).stdout
        _magic, _size, _max, data = raw.split(b"\n", 3)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    pixels = [Colour(*data[i:i + 3]) for i in range(0, len(data) - 2, 3)]
    if len(pixels) != _WIDTH * _HEIGHT:
        return None

    def ranked(found: list[Colour], share: float) -> Colour:
        order = sorted(found, key=lambda c: c.luminance)
        return order[int((len(order) - 1) * share)]

    return Backdrop(
        typical=ranked(pixels, 0.5),
        # Not the very brightest pixel: one lamp should not restyle the rice.
        brightest=ranked(pixels, 0.99),
        top=ranked(pixels[:_WIDTH * _BAR_ROWS], 0.99),
        material=how or material(),
        source=str(image),
    )
