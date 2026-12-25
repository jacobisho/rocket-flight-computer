"""Compare firmware/pins.h with the ESP32 pin nets on the finished board.

The board file is read directly. The GPIO number of each module pad comes from the module symbol in the
KiCad library, so a wrong pin in pins.h or a swapped net on the board both show up here.
"""
import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import find, find1, parse

LIB = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/RF_Module.kicad_sym"
FORBIDDEN = {0: "strapping", 3: "strapping", 45: "strapping", 46: "strapping", 19: "USB", 20: "USB",
             **{n: "module flash" for n in range(26, 33)}, **{n: "octal PSRAM" for n in (33, 34, 35, 36, 37)}}
HIGH_GLITCH = {18, 19, 20}                    # these pulse high for about 60 us at power up, S3 datasheet table 2-2
ADC1 = set(range(1, 11))


def main(header=os.path.join(ROOT, "firmware", "pins.h"), board=os.path.join(ROOT, "build", "board.json")):
    errors = []
    pins = {m[1]: int(m[2]) for m in re.finditer(r"#define PIN_(\w+)\s+(\d+)", open(header).read())}
    sym = next(s for s in find(parse(open(LIB).read()), "symbol") if s[1] == "ESP32-S3-WROOM-1")
    gpio_of_pad = {}
    for sub in find(sym, "symbol"):
        for p in find(sub, "pin"):
            m = re.fullmatch(r"IO(\d+)", find1(p, "name")[1])
            if m:
                gpio_of_pad[find1(p, "number")[1]] = int(m[1])
    net_of_gpio = {}
    for p in json.load(open(board))["pads"]:
        if p["ref"] == "U3" and p["pin"] in gpio_of_pad:
            net_of_gpio[gpio_of_pad[p["pin"]]] = p["net"]
    for name, gpio in pins.items():
        if net_of_gpio.get(gpio) != name:
            errors.append("PIN_%s is GPIO %d, but the board connects that pin to '%s'" % (name, gpio, net_of_gpio.get(gpio)))
        if gpio in FORBIDDEN:
            errors.append("PIN_%s uses GPIO %d, reserved for %s" % (name, gpio, FORBIDDEN[gpio]))
        if name.startswith("FIRE") and gpio in HIGH_GLITCH:
            errors.append("PIN_%s uses GPIO %d, which pulses high at power up" % (name, gpio))
        if ("SENSE" in name or "CONT" in name) and gpio not in ADC1:
            errors.append("PIN_%s is not on ADC1" % name)
    if len(set(pins.values())) != len(pins):
        errors.append("two names share one GPIO")
    for gpio, net in net_of_gpio.items():
        if net and not net.startswith("unconnected") and net not in pins and net != "BOOT":
            errors.append("board net %s on GPIO %d has no define" % (net, gpio))
    for e in errors:
        print("  FAIL ", e)
    print("pins.h: %d signals %s" % (len(pins), "do not all match the board" if errors else "match the board"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
