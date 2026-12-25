# Rocket flight computer

A 100 x 50 mm, 4 layer board for a student high-power rocket, drawn in KiCad 10. It measures the flight, logs it to flash, sends telemetry over LoRa radio at 915 MHz, and fires the igniters for two parachutes.

**Status: designed and simulated. It has not been manufactured or tested.**

![Board from above](renders/top.png)

## What is on it

| Part | Job |
|---|---|
| ESP32-S3-WROOM-1 | Processor, programmed over USB-C |
| ICM-42688-P, ADXL375, BMP390 | Motion sensor, high-g accelerometer (200 g), pressure sensor for altitude |
| W25Q128 | 16 MB flash for the flight log |
| RFM95W with SMA connector | 915 MHz LoRa radio |
| 5 pin connector | External u-blox GPS |
| AP63203 | 3.3 V switching regulator, runs from a 2 cell LiPo or USB |
| Two CSD16327Q3 MOSFETs | Drogue and main parachute channels |

The schematic is in [fab/schematic.pdf](fab/schematic.pdf).

## How the parachute channels stay safe

- Current has to pass a hardware arming switch and a MOSFET. If either is open, nothing fires.
- A 4.7k resistor and a 10 nF capacitor hold each MOSFET gate low while the processor boots.
- The firing pins do not pulse high at power up, according to the ESP32-S3 datasheet.
- A P-channel MOSFET blocks a reversed battery. Without it, current would flow through the igniters.
- To check that an igniter is connected, the board passes 63 uA through it. The e-match I designed for has a 40 mA test limit and a 0.30 A no-fire current.

## Results

Nothing here is measured. Simulated means ngspice, calculated means the scripts in `calc/` and `tools/`.

| Quantity | Value | How |
|---|---|---|
| Current into a 1 ohm igniter, 6.0 V and 8.4 V battery | 4.7 A and 6.5 A (all-fire is 0.60 A) | simulated |
| Highest gate voltage at boot, with a 45k pull-up left on | 0.39 V (MOSFET threshold is 0.9 V or more) | simulated |
| Igniter current with the battery reversed and armed | about 2 uA | simulated |
| Current if an igniter shorts after firing | 29 A simulated, 27 A calculated | both |
| Average load on 3.3 V | 142 mA | calculated, some loads assumed |
| Battery life, 500 mAh 2S | 5.1 h | calculated |
| Regulator temperature rise, average load | 7 C | calculated |
| Antenna trace, 0.34 mm wide | 50.2 ohm | calculated with a 2D field solver |
| Copper resistance in the longer igniter loop | 5.7 mohm | calculated from the board file |

![Simulation plots](docs/simulation.png)

The first version had only a 10k resistor on each gate. The simulation showed the gate reaching 1.04 V when the arming switch closed, which is above the lowest threshold. That is why the resistor is now 4.7k and has a capacitor beside it.

## Running it

You need KiCad 10, ngspice and Python 3. The scripts expect KiCad in `/Applications`.

```
pip install -r requirements.txt
zsh tools/check_all.sh         # ERC, DRC, pin map, layout, simulation, tests, under 2 minutes
zsh tools/check_all.sh full    # also compiles the bring-up sketch with arduino-cli
zsh tools/build_all.sh         # redraws and reroutes the board from tools/design.py
```

`tools/design.py` holds the parts, connections and placement. Rerouting needs Java 17 and Freerouting 1.9.0. Download `freerouting-1.9.0.jar` from its [releases page](https://github.com/freerouting/freerouting/releases/tag/v1.9.0) into `tools/`, and set `JAVA` if `java` is not version 17. The battery, igniter, USB and antenna copper is drawn by hand.

`firmware/pins.h` is the pin map, and `tools/check_pins.py` compares it with the finished board. `firmware/bringup` reads the ID of every chip and the battery voltage. It never fires a channel.

## Limits

- KiCad reports 0 errors and 0 unconnected nets. It gives 7 silkscreen warnings, 4 where the outline of the USB connector and ESP32 module reaches the board edge and 3 where the SMA marking touches a pad. No rule severities were changed. The minimum drill is set to 0.2 mm because the ESP32 footprint uses holes that size.
- There is no fuse. If an igniter shorts, firmware has to end the pulse within 100 ms.
- A MOSFET that fails shorted would fire its channel when the switch is closed.
- Continuity can only be read after arming.
- The ICM-42688-P and ADXL375 pinouts were not checked against the manufacturer datasheets, because I could not download them. That has to happen before ordering.
- Battery, wiring and switch resistance are estimates. So are the GPS and radio duty cycle.
- The simulation uses MOSFET models I fitted to datasheet values, not the manufacturers' models.
- No vibration, temperature or radio range work has been done.
