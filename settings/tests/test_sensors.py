"""What the sensors say, from a made-up machine, and when it becomes an alarm."""
import sys
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import blackwall_sensors as sensors  # noqa: E402


@pytest.fixture
def machine(tmp_path, monkeypatch):
    def put(path, text):
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(str(text))
    for path, text in {
        "sys/class/hwmon/hwmon0/name": "k10temp", "sys/class/hwmon/hwmon0/temp1_input": 44000, "sys/class/hwmon/hwmon0/temp1_label": "Tctl",
        "sys/class/hwmon/hwmon1/name": "asus", "sys/class/hwmon/hwmon1/fan1_input": 0, "sys/class/hwmon/hwmon1/fan1_label": "cpu_fan",
        "sys/class/power_supply/BAT1/status": "Charging", "sys/class/power_supply/BAT1/current_now": 3000000,
        "sys/class/power_supply/BAT1/voltage_now": 17000000, "sys/class/power_supply/BAT1/capacity": 60,
        "sys/bus/pci/devices/01/vendor": "0x10de", "sys/bus/pci/devices/01/class": "0x030000", "sys/bus/pci/devices/01/power/runtime_status": "suspended",
        "proc/stat": "cpu 1 1 1 1 1 1 1 1\ncpu0 10 0 10 80 0 0 0 0\n",
        "proc/meminfo": "MemTotal: 16000000 kB\nMemAvailable: 8000000 kB\n", "proc/diskstats": ""}.items():
        put(path, text)
    monkeypatch.setattr(sensors, "SYS", tmp_path / "sys")
    monkeypatch.setattr(sensors, "PROC", tmp_path / "proc")
    return put


def test_it_says_why_it_is_warm(machine):
    now = sensors.Reader().read()
    every = {s.key: s for _t, some in now["groups"] for s in some}
    assert every["cpu.heat"].value == 44 and every["bat.watts"].value == 51
    assert sensors.shown(every["fan.asus.fan1_input"].value, "rpm") == "Off"
    assert sensors.why(now) == "The battery is charging with 51 W, which warms the case. The fans are off"
    assert now["rtx"] == "asleep"


def test_a_sleeping_rtx_is_never_asked(machine, monkeypatch):
    monkeypatch.setattr(sensors.subprocess, "run", lambda *_a, **_k: pytest.fail("this wakes it"))
    assert sensors.rtx_now() == {}
    machine("sys/bus/pci/devices/01/power/runtime_status", "active")
    monkeypatch.setattr(sensors, "holders", lambda: ["Hyprland"])        # awake, but nobody works with it: let it fall asleep
    assert sensors.rtx_now() == {}


def test_what_is_critical(machine, monkeypatch):
    assert sensors.critical() == []
    machine("sys/class/hwmon/hwmon0/temp1_input", 98000)
    machine("proc/meminfo", "MemTotal: 16000000 kB\nMemAvailable: 800000 kB\n")
    monkeypatch.setattr(sensors, "rtx_now", lambda: {"heat": 88.0})
    assert [one["key"] for one in sensors.critical()] == ["cpu", "rtx", "memory"]


def test_the_i_says_what_is_normal(machine):
    said = sensors.advice("rtx.heat")
    assert said.startswith("Normal: ") and "High from 84 °C, critical from 87 °C" in said and "Try: " in said
    assert sensors.advice("disk.read") == ""
    assert sensors.Sensor("cpu.heat", "", 91, "°C").level == "high" and sensors.Sensor("cpu.heat", "", 98, "°C").level == "critical"
    assert sensors.badge([{"key": "cpu", "title": "Processor at 98 °C"}, {"key": "memory", "title": "x"}]) == "Processor 98° +1"


def test_an_alarm_is_said_once(machine):
    loader = SourceFileLoader("bw_power_alarms", str(SCRIPTS / "blackwall-power"))
    power = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(power)
    alarms, hot, full = power.Alarms(), {"key": "cpu"}, {"key": "memory"}
    assert alarms.look(0, [hot]) == []                  # a short peak
    assert alarms.look(10, []) == []
    assert alarms.look(20, [hot]) == [] and alarms.look(40, [hot]) == [hot]
    assert alarms.look(50, [hot, full]) == [full]       # memory does not wait
    assert alarms.look(1800, [hot]) == []
    assert alarms.look(1840, [hot]) == [hot]            # half an hour later it is still too hot


def test_which_fan_curve_is_on(tmp_path, monkeypatch):
    chip = tmp_path / "hwmon9"
    chip.mkdir()
    monkeypatch.setattr(sensors, "chips", lambda: {})
    assert sensors.fans_now() == ""                     # a machine without such fans says nothing
    monkeypatch.setattr(sensors, "chips", lambda: {"asus_custom_fan_curve": [chip]})
    (chip / "pwm1_auto_point1_temp").write_text("30\n")
    (chip / "pwm1_enable").write_text("1\n")
    assert sensors.fans_now().startswith("Soft")
    (chip / "pwm1_enable").write_text("2\n")
    assert sensors.fans_now().startswith("As shipped")
