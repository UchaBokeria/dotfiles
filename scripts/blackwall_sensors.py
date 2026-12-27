"""What the machine measures: heat, fans, power, clocks, load. Only reads /sys and
/proc, needs no rights, and never touches a sleeping NVIDIA card."""
from __future__ import annotations

import os
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

SYS, PROC = Path("/sys"), Path("/proc")
CPUS = ("k10temp", "coretemp", "zenpower")
FANS = {"cpu_fan": "Processor fan", "gpu_fan": "RTX fan", "mid_fan": "Middle fan"}


@dataclass
class Sensor:
    key: str
    name: str
    value: float
    unit: str               # °C, %, W, GHz, rpm, GB, MB/s, V, or "" for a plain number
    hot: float = 0          # from here on it is worth a warning


def text(path: Path) -> str:
    try:
        return path.read_text().strip()
    except (OSError, ValueError):
        return ""


def number(path: Path) -> float | None:
    try:
        return float(text(path))
    except ValueError:
        return None


def shown(value: float, unit: str) -> str:
    """A number as it is read: no more digits than mean something."""
    if unit == "rpm":
        return f"{value:.0f} rpm" if value else "Off"
    if unit == "°C":
        return f"{value:.0f} °C"
    if unit == "%":
        return f"{value:.0f}%"
    if unit == "":
        return f"{value:.0f}"
    return f"{value:.{2 if unit in ('GHz', 'V') else 1}f} {unit}"


def chips() -> dict[str, list[Path]]:
    found: dict[str, list[Path]] = {}
    for chip in sorted((SYS / "class/hwmon").glob("hwmon*"), key=lambda p: int(p.name[5:] or 0)):
        found.setdefault(text(chip / "name"), []).append(chip)
    return found


def heats(chip: Path) -> list[tuple[str, float]]:
    """(label, degrees) of one chip. A sensor that is not wired says 0 or less."""
    out = []
    for file in sorted(chip.glob("temp*_input"), key=lambda p: int(re.sub(r"\D", "", p.name))):
        value = number(file)
        if value is not None and 0 < value < 150_000:
            out.append((text(chip / file.name.replace("_input", "_label")), value / 1000))
    return out


def cards() -> list[Path]:
    """Graphics chips whose numbers may be read; an NVIDIA card would have to wake up for it."""
    return [c / "device" for c in sorted((SYS / "class/drm").glob("card[0-9]*")) if c.name[4:].isdigit() and text(c / "device/vendor") != "0x10de"]


def holders(nodes: str = r"\d+|-uvm") -> list[str]:
    """Programs with the card open. Reads /proc only, which never wakes it."""
    found = set()
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            for fd in (proc / "fd").iterdir():
                target = os.readlink(fd)
                if re.fullmatch(rf"/dev/nvidia({nodes})", target):
                    found.add(text(proc / "comm"))
                    break
        except OSError:
            continue
    return sorted(found - {""})


def rtx() -> str:
    for dev in (SYS / "bus/pci/devices").glob("*"):
        if text(dev / "vendor") == "0x10de" and text(dev / "class").startswith("0x03"):
            return "awake" if text(dev / "power/runtime_status") == "active" else "asleep"
    return ""


def rtx_now() -> dict:
    """Its own numbers, only while a program uses it: asking alone would keep it awake."""
    if rtx() != "awake" or not [h for h in holders() if h not in ("Hyprland", "Xorg", "Xwayland")]:
        return {}
    try:
        said = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu,power.draw,utilization.gpu,memory.used,memory.total,clocks.gr",
                               "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=4).stdout
        return dict(zip(("heat", "watts", "load", "used", "total", "clock"), map(float, said.strip().split("\n")[0].split(","))))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}


#: Where it gets serious. The processor: AMD and Intel both give 100 °C as the most,
#: and it slows itself down there. The RTX 5060 Laptop says it of itself (nvidia-smi
#: -q -d TEMPERATURE): 87 °C is its most, it slows down at 89 and switches off at 92.
CPU_MOST, RTX_MOST = 97, 87
MEMORY_LEAST = 7        # percent still free


def critical() -> list[dict]:
    """What is too hot or nearly used up at this moment."""
    out = []
    now = brief()
    if now["cpu"] >= CPU_MOST:
        out.append({"key": "cpu", "title": f"Processor at {now['cpu']} °C", "body": "Its limit is 100 °C, so it slows itself down. Give it air, or close what works hard"})
    if now["gpu"] >= CPU_MOST:
        out.append({"key": "gpu", "title": f"Radeon graphics at {now['gpu']} °C", "body": "Its limit is 100 °C. Give it air, or close what works hard"})
    if (card := rtx_now()) and card["heat"] >= RTX_MOST:
        out.append({"key": "rtx", "title": f"RTX at {card['heat']:.0f} °C", "body": "It slows down at 89 °C and switches off at 92 °C. Stop the game or the AI for a moment"})
    if (free := free_memory()) < MEMORY_LEAST:
        out.append({"key": "memory", "title": f"Memory is almost full, {free:.0f}% left", "body": ""})
    return out


def free_memory() -> float:
    """Percent of the memory that programs can still get."""
    size = {k: int(v.split()[0]) for k, _, v in (line.partition(":") for line in text(PROC / "meminfo").splitlines()) if v.split()}
    return 100 * size["MemAvailable"] / size["MemTotal"] if size.get("MemTotal") else 100.0


def brief() -> dict:
    """The few numbers the battery panel has room for."""
    found = chips()
    first = lambda names: next((h[0][1] for n in names for c in found.get(n, []) if (h := heats(c))), 0)
    fans = [number(f) or 0 for c in found.get("asus", []) for f in c.glob("fan*_input")]
    return {"cpu": round(first(CPUS)), "gpu": round(first(["amdgpu"])), "ssd": round(first(["nvme"])), "fan": round(max(fans, default=0))}


class Reader:
    """Loads and rates are differences, so one reader is kept and asked again and again."""

    def __init__(self):
        self.last: dict[str, tuple[float, float]] = {}
        self.cores: list[tuple[int, int]] = []
        self.card, self.asked = {}, 0.0         # the RTX is asked less often: who uses it takes a walk through /proc

    def rate(self, key: str, total: float) -> float:
        now = time.monotonic()
        then, before = self.last.get(key, (now, total))
        self.last[key] = now, total
        return max(0.0, total - before) / (now - then) if now > then else 0.0

    def loads(self) -> list[float]:
        rows = [list(map(int, line.split()[1:9])) for line in text(PROC / "stat").splitlines() if re.match(r"cpu\d", line)]
        now = [(sum(r), r[3] + r[4]) for r in rows]
        before, self.cores = self.cores if len(self.cores) == len(now) else now, now
        return [100 * (1 - (i1 - i0) / (t1 - t0)) if t1 > t0 else 0.0 for (t0, i0), (t1, i1) in zip(before, now)]

    def read(self) -> dict:
        found = chips()
        loads = self.loads()
        clocks = [(number(p) or 0) / 1e6 for p in sorted((SYS / "devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq"),
                                                         key=lambda p: int(p.parts[-3][3:]))]
        groups = [("Processor", self.processor(found, loads, clocks)), ("Graphics", self.graphics(found)), ("RTX", self.nvidia()),
                  ("Fans", self.fans(found)), ("Battery", self.battery()), ("Memory", self.memory()),
                  ("Disk and network", self.moving(found)), ("Elsewhere", self.elsewhere(found))]
        return {"groups": [(title, sensors) for title, sensors in groups if sensors],
                "cores": [(load, clocks[i] if i < len(clocks) else 0) for i, load in enumerate(loads)], "rtx": rtx()}

    def processor(self, found, loads, clocks) -> list[Sensor]:
        out = []
        for chip in (c for n in CPUS for c in found.get(n, [])):
            for label, heat in heats(chip):
                whole = not label.startswith("Core ")
                out.append(Sensor("cpu.heat" if whole and not out else f"cpu.{label}", "Temperature" if whole and not out else label or "Temperature", heat, "°C", 90))
        if loads:
            out.append(Sensor("cpu.load", "Load", sum(loads) / len(loads), "%", 90))
        if clocks:
            out += [Sensor("cpu.clock", "Speed, average", sum(clocks) / len(clocks), "GHz"), Sensor("cpu.top", "Speed, fastest core", max(clocks), "GHz")]
        slowed = number(SYS / "devices/system/cpu/cpu0/thermal_throttle/package_throttle_count")
        if slowed is not None:
            out.append(Sensor("cpu.slowed", "Slowed down by heat, times since start", slowed, ""))
        return out

    def graphics(self, found) -> list[Sensor]:
        out = []
        for chip in found.get("amdgpu", []):
            out += [Sensor("gpu.heat", "Temperature", heat, "°C", 90) for _label, heat in heats(chip)[:1]]
            if (clock := number(chip / "freq1_input")) is not None:
                out.append(Sensor("gpu.clock", "Speed", clock / 1e9, "GHz"))
            watts = number(chip / "power1_average") or number(chip / "power1_input")
            if watts is not None:       # on a processor with graphics inside this counts both
                out.append(Sensor("gpu.watts", "Power, with the processor", watts / 1e6, "W"))
        for card in cards()[:1]:
            if (busy := number(card / "gpu_busy_percent")) is not None:
                out.append(Sensor("gpu.load", "Load", busy, "%", 95))
            used = sum(number(card / f"mem_info_{kind}_used") or 0 for kind in ("vram", "gtt"))
            if used:
                out.append(Sensor("gpu.memory", "Memory in use", used / 1e9, "GB"))
        return out

    def nvidia(self) -> list[Sensor]:
        if time.monotonic() - self.asked > 3:
            self.card, self.asked = rtx_now(), time.monotonic()
        card = self.card
        return [Sensor("rtx.heat", "Temperature", card["heat"], "°C", RTX_MOST), Sensor("rtx.load", "Load", card["load"], "%"),
                Sensor("rtx.watts", "Power", card["watts"], "W"), Sensor("rtx.clock", "Speed", card["clock"] / 1000, "GHz"),
                Sensor("rtx.memory", f"Memory in use, of {card['total'] / 1024:.0f} GB", card["used"] / 1024, "GB")] if card else []

    def fans(self, found) -> list[Sensor]:
        out = []
        for name, some in found.items():
            for chip in some if name != "acpi_fan" else []:
                for file in sorted(chip.glob("fan*_input")):
                    if (speed := number(file)) is not None:
                        label = text(chip / file.name.replace("_input", "_label"))
                        out.append(Sensor(f"fan.{name}.{file.name}", FANS.get(label, label or "Fan"), speed, "rpm"))
        return out

    def battery(self) -> list[Sensor]:
        bat = next(iter(sorted((SYS / "class/power_supply").glob("BAT*"))), None)
        if not bat:
            return []
        get = lambda name: number(bat / name) or 0
        volts = get("voltage_now") / 1e6
        watts = get("power_now") / 1e6 or get("current_now") / 1e6 * volts
        kind = "energy" if (bat / "energy_full").exists() else "charge"
        full, design = get(f"{kind}_full"), get(f"{kind}_full_design")
        out = [Sensor("bat.charge", "Charge", get("capacity"), "%"),
               Sensor("bat.watts", {"Charging": "Charging with", "Discharging": "The laptop uses"}.get(text(bat / "status"), "Power"), abs(watts), "W"),
               Sensor("bat.volts", "Voltage", volts, "V")]
        if design:
            out.append(Sensor("bat.health", "Health", 100 * full / design, "%"))
        if cycles := get("cycle_count"):
            out.append(Sensor("bat.cycles", "Full charges so far", cycles, ""))
        return out

    def memory(self) -> list[Sensor]:
        memory = {k: int(v.split()[0]) / 1e6 * 1.024 for k, _, v in (line.partition(":") for line in text(PROC / "meminfo").splitlines()) if v.split()}
        if "MemTotal" not in memory:
            return []
        used = memory["MemTotal"] - memory["MemAvailable"]
        out = [Sensor("mem.load", "In use", 100 * used / memory["MemTotal"], "%", 90), Sensor("mem.used", "Used", used, "GB"),
               Sensor("mem.free", "Free for programs", memory["MemAvailable"], "GB")]
        if memory.get("SwapTotal"):
            out.append(Sensor("mem.swap", "Moved to swap", memory["SwapTotal"] - memory["SwapFree"], "GB"))
        return out

    def moving(self, found) -> list[Sensor]:
        out = []
        for i, chip in enumerate(found.get("nvme", [])):
            out += [Sensor(f"ssd.heat.{i}", "SSD temperature" + (f" {i + 1}" if i else ""), heat, "°C", 75) for _label, heat in heats(chip)[:1]]
        read = wrote = 0
        for line in text(PROC / "diskstats").splitlines():
            part = line.split()
            if re.fullmatch(r"nvme\d+n\d+|sd[a-z]+|vd[a-z]+|mmcblk\d+", part[2]):
                read, wrote = read + int(part[5]) * 512, wrote + int(part[9]) * 512
        out += [Sensor("disk.read", "Reading", self.rate("read", read) / 1e6, "MB/s"), Sensor("disk.write", "Writing", self.rate("wrote", wrote) / 1e6, "MB/s")]
        down = up = 0
        for net in (SYS / "class/net").glob("*"):
            if (net / "device").exists():       # a real one, not a tunnel that counts the same bytes again
                down, up = down + (number(net / "statistics/rx_bytes") or 0), up + (number(net / "statistics/tx_bytes") or 0)
        return out + [Sensor("net.down", "Download", self.rate("down", down) / 1e6, "MB/s"), Sensor("net.up", "Upload", self.rate("up", up) / 1e6, "MB/s")]

    def elsewhere(self, found) -> list[Sensor]:
        out = []
        for name, some in found.items():
            title = "Wi-Fi" if re.match(r"mt7|iwlwifi|ath\d|rtw", name) else "Chipset" if name.startswith("pch_") else "Mainboard" if name == "acpitz" else ""
            for chip in some if title else []:
                out += [Sensor(f"{name}.heat", f"{title} temperature", heat, "°C", 90) for _label, heat in heats(chip)[:1]]
        return out


def why(now: dict) -> str:
    """In a sentence, what makes it warm at this moment."""
    at = {s.key: s for _t, sensors in now["groups"] for s in sensors}
    value = lambda key: at[key].value if key in at else 0
    fans = [s.value for key, s in at.items() if key.startswith("fan.")]
    said = []
    if "bat.watts" in at and at["bat.watts"].name.startswith("Charging") and value("bat.watts") >= 25:
        said.append(f"The battery is charging with {value('bat.watts'):.0f} W, which warms the case")
    if value("cpu.load") >= 35:
        said.append(f"The processor is {value('cpu.load'):.0f}% busy")
    if now["rtx"] == "awake":
        said.append("The RTX is awake")
    if value("cpu.heat") >= 90 and not said:
        said.append("The processor is hot without much work: dust, or something covers the air holes")
    if not said:
        return "Nothing works hard right now"
    return ". ".join(said) + (". The fans are off" if fans and not any(fans) else "")
