"""blackwall-power against a made-up /sys, so it can be tested on a desktop."""

from __future__ import annotations

import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "blackwall-power"


@pytest.fixture
def power(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.dont_write_bytecode", True)
    loader = importlib.machinery.SourceFileLoader("blackwall_power", str(SCRIPT))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("blackwall_power", loader))
    loader.exec_module(module)
    for name in ("SUPPLIES", "RUN", "STATE", "IDLE"):
        monkeypatch.setattr(module, name, tmp_path / name)
    monkeypatch.setattr(module, "SETTINGS", tmp_path / "power.json")
    module.calls = []
    monkeypatch.setattr(module, "run", lambda *a, **k: module.calls.append(a) or "")
    monkeypatch.setattr(module, "hyprctl", lambda *a: module.calls.append(a) or "")
    monkeypatch.setattr(module, "holders", lambda nodes="": [])
    monkeypatch.setattr(module, "rtx", lambda: {"present": True, "awake": False, "holders": []})
    return module


def supply(power, name, **values):
    folder = power.SUPPLIES / name
    folder.mkdir(parents=True, exist_ok=True)
    for key, value in values.items():
        (folder / key).write_text(f"{value}\n")


def laptop(power, percent=60, online=0, status="Discharging"):
    supply(power, "BAT1", type="Battery", capacity=percent, status=status, voltage_now=16000000,
           charge_now=2000000, charge_full=4000000, charge_full_design=4200000,
           current_now=1000000, charge_control_end_threshold=80)
    supply(power, "ACAD", type="Mains", online=online)


def test_a_mouse_battery_is_not_a_laptop(power):
    supply(power, "hidpp_battery_0", type="Battery", scope="Device", capacity=40)
    assert power.battery() is None
    assert power.bar()["text"] == ""


def test_time_left_and_watts(power):
    laptop(power)
    info = power.battery_info()
    assert (info["watts"], info["left"], info["state"]) == (16.0, "2h 00m", "battery")


@pytest.mark.parametrize("percent,state", [(50, "battery"), (20, "low"), (10, "critical")])
def test_low_battery_changes_state(power, percent, state):
    laptop(power, percent)
    assert power.bar()["class"] == state


@pytest.mark.parametrize("online,step,acts", [
    (0, "lock-battery", True), (1, "lock-battery", False),
    (0, "lock-charger", True), (1, "lock-charger", True),
    (0, "sleep", True), (1, "sleep", False),
    (0, "off-battery", True), (1, "off-battery", False),
])
def test_idle_steps_follow_the_charger(power, online, step, acts):
    laptop(power, online=online)
    power.idle(step)
    assert bool(power.calls) is acts


@pytest.mark.parametrize("online", [0, 1])
@pytest.mark.parametrize("step", ["dim", "off-battery", "sleep"])
def test_keep_awake_keeps_the_screen_and_the_machine_on(power, online, step):
    laptop(power, online=online)
    power.save(awake=True)
    power.idle(step)
    assert power.calls == []


@pytest.mark.parametrize("online", [0, 1])
def test_keep_awake_dims_after_a_quarter_of_an_hour(power, online, monkeypatch):
    laptop(power, online=online)
    power.save(awake=True)
    light = ["80"]
    monkeypatch.setattr(power, "brightness", lambda to=None: light.append(to) if to else int(light[-1]))
    power.idle("off-charger")
    assert light[-1] == "10" and power.calls == []
    power.idle("undim")
    assert light[-1] == "80"


def test_a_reboot_while_dimmed_does_not_lose_the_brightness(power, monkeypatch):
    laptop(power)
    light = ["80"]
    monkeypatch.setattr(power, "brightness", lambda to=None: light.append(to) if to else int(light[-1]))
    power.idle("dim")
    assert light[-1] == "10"
    monkeypatch.setattr(power, "RUN", power.RUN.with_name("RUN-after-reboot"))
    power.idle("undim")
    assert light[-1] == "80"


@pytest.mark.parametrize("asked, given", [("1", "41%"), ("40", "41%"), ("60", "60%")])
def test_nothing_goes_below_the_lowest_brightness(power, asked, given):
    power.write(power.STATE / "settings.json", '{"power": {"lowest": 41}}')
    power.brightness(asked)
    assert power.calls[0][-1] == given


def test_dimming_and_a_dark_start_stop_at_the_lowest_brightness(power, monkeypatch):
    laptop(power)
    power.write(power.STATE / "settings.json", '{"power": {"lowest": 41}}')
    light = ["80"]
    monkeypatch.setattr(power, "brightness", lambda to=None: light.append(to) if to else int(light[-1]))
    power.idle("dim")
    assert light[-1] == "41"
    light.append("12")
    power.keep_light()
    assert light[-1] == "41"


def test_keep_awake_still_locks(power):
    laptop(power)
    power.save(awake=True)
    power.idle("lock-battery")
    power.idle("lock-charger")
    assert power.calls == [("loginctl", "lock-session")] * 2


def test_keep_awake_still_lets_the_screen_come_back(power):
    laptop(power)
    power.save(awake=True)
    power.idle("on")
    assert power.calls


def test_asking_for_awake_does_not_switch_it(power):
    power.main(["awake"])
    assert power.settings()["awake"] is False


def test_unplugged_between_the_two_locks_still_locks(power):
    laptop(power, online=1)
    power.idle("lock-battery")
    assert power.calls == []
    laptop(power, online=0)
    power.catch_up(0)
    assert power.calls == [("loginctl", "lock-session")]
    power.catch_up(5)
    power.idle("lock-charger")
    assert power.calls == [("loginctl", "lock-session")] * 2


def test_unplugged_long_after_the_sleep_step_still_sleeps(power):
    laptop(power, online=1)
    power.idle("sleep")
    laptop(power, online=0)
    power.catch_up(10)
    assert power.calls == []
    power.catch_up(61)
    assert power.calls == [("systemctl", "suspend")]


def test_input_clears_the_skipped_steps(power):
    laptop(power, online=1)
    power.idle("lock-battery")
    power.idle("active")
    laptop(power, online=0)
    power.catch_up(61)
    assert power.calls == []


def test_a_program_computing_on_the_card_stops_sleep(power, monkeypatch):
    laptop(power)
    monkeypatch.setattr(power, "holders", lambda nodes="": ["ollama"])
    power.idle("sleep")
    assert power.calls == []


def test_key_colour_is_vivid_and_greys_stay_white(power):
    from types import SimpleNamespace as C
    r, g, b = power.key_colour(C(r=197, g=107, b=61))
    assert r == 255 and r > g > b and b < 90
    assert min(power.key_colour(C(r=150, g=152, b=155))) > 230


def test_fade_ends_on_the_colour_and_never_goes_dark(power):
    path = power.fade((255, 0, 0), (0, 0, 255), 14)
    assert len(path) == 14 and path[-1] == (0, 0, 255)
    assert min(sum(v * v for v in c) ** 0.5 for c in path) > 250


def test_calm_or_battery_changes_once(power, monkeypatch):
    calls = []

    def run(*cmd, **_):
        if "tree" in cmd:
            return "/xyz\n/xyz/ljones/aura/19b6\n"
        if "get-property" in cmd:
            return "(uu(yyy)(yyy)ss) 0 0 166 0 0 0 0 0 \"Med\" \"Right\"\n"
        calls.append(cmd)
        return ""
    monkeypatch.setattr(power, "run", run)
    monkeypatch.setattr(power, "keyboard", lambda level=None: "2")
    monkeypatch.setattr(power.time, "sleep", lambda s: None)
    monkeypatch.setattr(power, "supply_online", lambda: False)
    power.keyboard_colour("white")
    assert len(calls) == 1 and calls[0][-8:-5] == ("255", "255", "255")
    monkeypatch.setattr(power, "supply_online", lambda: True)
    calls.clear()
    power.keyboard_colour()
    assert len(calls) == 14


def test_only_sharp_sizes_are_offered(power):
    fit = [f"{s:g}" for s in power.scales(2880, 1800)]
    assert {"1", "1.25", "1.5", "2", "3"} <= set(fit) and "1.1" not in fit


def test_charge_limit_takes_any_level(power, monkeypatch):
    laptop(power)
    said = []
    monkeypatch.setattr(power, "run", lambda *cmd, **_: said.append(cmd[2:]) or "")
    monkeypatch.setattr(power, "refresh_surfaces", lambda: None)
    for arg in ("65", "+5", "-5", "7", "250", "full"):
        assert power.main(["charge", arg]) == 0
    assert said == [("limit", "65"), ("limit", "85"), ("limit", "75"), ("limit", "20"), ("limit", "100"), ("oneshot",)]
    assert power.main(["charge", "lots"]) == 2


def test_low_battery_levels_are_free(power, monkeypatch):
    monkeypatch.setattr(power, "tuned", lambda *_: "15, 40 and 3; 400")
    assert power.warn_levels() == [40, 15, 3]


def test_a_usb_charger_that_hardly_charges_is_noticed(power):
    bat = {"plugged": "usb-c", "percent": 50, "limit": 80, "status": "Charging", "watts": 45.0}
    assert power.slow_usb(bat) == ""
    assert "limit" in power.slow_usb(bat | {"watts": 2.0})
    assert "cable" in power.slow_usb(bat | {"status": "Discharging", "limit": 100})
    assert power.slow_usb(bat | {"watts": 0.0, "percent": 79}) == ""
    assert power.slow_usb(bat | {"plugged": "charger", "watts": 2.0}) == ""
