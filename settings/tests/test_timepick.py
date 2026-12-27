"""The wheels of the time picker."""
import pytest

pytest.importorskip("gi")
import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

if not Gtk.init_check():
    pytest.skip("no screen", allow_module_level=True)
from blackwall_settings.timepick import Wheel  # noqa: E402


def test_a_wheel_goes_round_and_parts_of_a_notch_add_up():
    wheel = Wheel(24, 23, lambda: None, "Hour")
    wheel.glide(wheel.to + 1)
    assert wheel.value == 0
    for _ in range(8):
        wheel.glide(wheel.to + 0.125)
    wheel.settle()
    assert wheel.value == 1
