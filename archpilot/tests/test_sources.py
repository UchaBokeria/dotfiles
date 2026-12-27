"""Every module compiles without a warning, so a newer Python still loads it."""

from __future__ import annotations

import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SOURCES = sorted([*(ROOT / "src").rglob("*.py"), *(ROOT / "hooks").glob("*.py")])


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: p.name)
def test_compiles_cleanly(path):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        compile(path.read_text(), str(path), "exec")


def test_css_is_loaded_the_current_way():
    """GTK 4.12 deprecated load_from_data; only the fallback may call it."""
    source = (ROOT / "src/archpilot/ui/gtk_app.py").read_text()
    assert source.count("load_from_data(") == 1 and "load_from_string(" in source
