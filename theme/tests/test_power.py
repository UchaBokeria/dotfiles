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


def test_keep_awake_stops_sleep_but_not_the_lock(power):
    laptop(power)
    power.save(awake=True)
    power.idle("sleep")
    assert power.calls == []
    power.idle("lock-battery")
    assert power.calls == [("loginctl", "lock-session")]


def test_unplugged_between_the_two_locks_still_locks(power):
    laptop(power, online=1)
    power.save(awake=True)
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
