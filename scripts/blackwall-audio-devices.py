"""List pipewire audio devices of one direction, as JSON.

Read from pw-dump rather than pactl: pactl's source list only covers
ALSA-backed devices and the auto-generated monitors, so a loopback source -
which is the *only* input this machine has - is invisible to it.

Hidden here: `.monitor` nodes (pulse's automatic loopback of every sink, which
would offer "record my own speakers" as an input device) and `input.*` nodes
(the sink half of a loopback pair, which is plumbing, not somewhere you would
choose to send audio).
"""
import json
import re
import shlex
import sys

WANT = "Audio/Sink" if sys.argv[1] == "sink" else "Audio/Source"
DEFAULT = sys.argv[2] if len(sys.argv) > 2 else ""

SINK = WANT == "Audio/Sink"


def kind(text: str) -> tuple[str, str]:
    """(sign, what it is) from the device's own words."""
    low = text.lower()
    for words, sign, about in ((r"head(phone|set)|earbud|airpod|buds", "\U000f02cb", "Headphones"), (r"hdmi|displayport", "\U000f0379", "Screen"),
                               (r"bluez", "\U000f00af", "Bluetooth"), (r"usb", "\U000f0553", "USB")):
        if re.search(words, low):
            return sign, about
    return ("\U000f04c3", "Speakers") if SINK else ("\U000f036c", "Microphone")


out = []
for obj in json.load(sys.stdin):
    if obj.get("type") != "PipeWire:Interface:Node":
        continue
    props = (obj.get("info") or {}).get("props") or {}
    if not (props.get("media.class") or "").startswith(WANT):
        continue
    name = props.get("node.name") or ""
    if name.endswith(".monitor") or name.startswith("input."):
        continue
    said = props.get("node.description") or name
    sign, about = kind(f"{said} {name}")
    # "Built-in Audio Digital Stereo (HDMI) [RTK FHD HDR]": the part in brackets
    # is the thing on the desk, the rest is the card that drives it.
    screen = re.search(r"\[([^\]]+)\]", said)
    if props.get("node.link-group"):
        sign, about = "\U000f075a", "What is playing, not the room"
    out.append({
        "glyph": sign, "about": about,
        "short": screen[1] if screen else re.sub(r"\s*(Analog|Digital) Stereo.*$", "", said) or said,
        "id": obj["id"],
        "name": name,
        # Quoted for a shell: a Bluetooth device brings its own name, and the panel
        # puts it into the command of a click.
        "arg": shlex.quote(name),
        "desc": props.get("node.description") or name,
        "active": name == DEFAULT,
        # A loopback source hears whatever is playing, not the room. Saying so
        # is the difference between a working mic slider and a confusing one.
        "loopback": bool(props.get("node.link-group")),
    })

out.sort(key=lambda d: (not d["active"], d["desc"].lower()))
print(json.dumps(out))
