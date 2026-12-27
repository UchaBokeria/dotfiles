"""A right click on the bar opens Settings or a window of the rice, on a card that exists."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLICKS = [c for f in (ROOT / "waybar/modules").glob("*.json*") for c in re.findall(r'"on-click-right": "([^"]+)"', f.read_text())]


def test_no_right_click_opens_somebody_elses_window():
    assert CLICKS
    assert not [c for c in CLICKS if re.search("pavucontrol|nm-connection|blueman|launcher_t", c)]


def test_the_cards_exist():
    pages = (ROOT / "settings/blackwall_settings/pages.py").read_text()
    for place in re.findall(r"blackwall-settings ([\w:-]+)", " ".join(CLICKS)):
        page, _, card = place.partition(":")
        assert f'Page("{page}"' in pages, place
        assert not card or re.search(rf'\("{card}', pages), place
