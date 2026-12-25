"""Hand calculations for the board: power, heat, battery life, igniter current, continuity, buses.

Every input says where it came from. DS = manufacturer datasheet that was read, ASSUMED = my estimate.
Run: python calc/budget.py. The functions are also used by the tests.
"""
import math

V_FULL, V_EMPTY = 8.4, 6.0          # 2S LiPo, 4.2 V and 3.0 V per cell
V33 = 3.3

# name: (current in A, fraction of the time it is on, source)
LOADS = {
    "ESP32-S3, both cores at 240 MHz, Wi-Fi off": (0.0813, 1.00, "DS module v1.8 table 6-6"),
    "RFM95W transmitting at +17 dBm": (0.090, 0.20, "DS V2.0, 20% air time ASSUMED"),
    "RFM95W receiving": (0.0103, 0.80, "DS V2.0"),
    "W25Q128 page program": (0.025, 0.10, "DS max, 10% duty ASSUMED"),
    "ICM-42688-P, 6 axis low noise": (0.00088, 1.00, "TDK product listing"),
    "BMP390 measuring": (0.00073, 1.00, "DS peak"),
    "ADXL375": (0.0002, 1.00, "ASSUMED"),
    "External u-blox GPS": (0.030, 1.00, "ASSUMED"),
    "Status LED": (0.0013, 0.50, "(3.3 - 2.0) / 1k"),
}
WIFI_PEAK = 0.355                    # A, DS module table 6-4, only if Wi-Fi is switched on during setup
BUCK_EFF = 0.85                      # ASSUMED, on the low side of the curves in the AP63203 datasheet
BUCK_THETA = 89.0                    # C/W, DS, TSOT26 on a small single layer board
BUCK_VMIN = 3.8                      # V, lowest recommended input, DS

BATT_MAH, USABLE = 500, 0.8
R_BATT, R_ARM, R_LEADS = 0.060, 0.020, 0.200       # ohm, ASSUMED
R_BOARD = 0.006                                    # ohm, rounded up from tools/check_layout.py
R_MATCH = (0.8, 1.0, 1.2)            # ohm, MJG initiator, 1 ohm +/- 0.2
I_NOFIRE, I_ALLFIRE, I_TEST = 0.30, 0.60, 0.040    # A, same source (cobrafiringsystems.com listing)
RDS_N, RDS_P = 0.0065, 0.017         # ohm, max at Vgs 3 V (CSD16327Q3) and 4.5 V (DMP3013SFV), DS
HOT = 1.5                            # resistance rise when hot, ASSUMED
THETA_N = 55.0                       # C/W, DS, 1 square inch of copper

R_TOP, R_BOT = 100e3, 33e3
R_PULLUP_ESP, R_GATE_PD = 45e3, 4.7e3               # ohm, ESP32 weak pull-up from DS, R8/R12
VTH_MIN = 0.9                                      # V, CSD16327Q3 DS


def average_load():
    return sum(i * d for i, d, _ in LOADS.values())


def peak_load():
    return LOADS["ESP32-S3, both cores at 240 MHz, Wi-Fi off"][0] + 0.090 + 0.025 + 0.030 + 0.0031


def battery_current(i33, vbat, eff=BUCK_EFF, vf=0.35):
    return V33 * i33 / eff / (vbat - vf)


def buck_heat(i33, eff=BUCK_EFF):
    p = V33 * i33 * (1 / eff - 1)
    return p, p * BUCK_THETA


def battery_life_h():
    return BATT_MAH / 1000 * USABLE / battery_current(average_load(), 7.4)


def igniter_current(vbat, r_match):
    return vbat / (R_BATT + R_ARM + R_LEADS + R_BOARD + r_match + RDS_N + RDS_P)


def continuity_current(vbat=V_FULL, r_top=R_TOP):
    return vbat / (r_top + R_BOT)


def boot_gate_voltage():
    return V33 * R_GATE_PD / (R_GATE_PD + R_PULLUP_ESP)


def holdup_ms(v0, i33, c=100e-6):
    return 1e3 * c * (v0 ** 2 - BUCK_VMIN ** 2) / 2 / (V33 * i33 / BUCK_EFF)


def ipc2221_width(i, dt=20, oz=1.0, inner=False):
    """Trace width in mm for a steady current, IPC-2221 curve fit."""
    k = 0.024 if inner else 0.048
    area = (i / (k * dt ** 0.44)) ** (1 / 0.725)
    return area / (1.378 * oz) * 0.0254


def fuse_time(i, width_mm, t_um=35.0, rise=200.0):
    """Seconds for copper to warm by `rise` C with no cooling at all."""
    area = width_mm * 1e-3 * t_um * 1e-6
    rho = 1.72e-8 * (1 + 0.0039 * rise / 2)
    return 8960 * 385 * rise * area ** 2 / (rho * i ** 2)


def main():
    avg, pk = average_load(), peak_load()
    print("POWER BUDGET (3.3 V rail)")
    for name, (i, d, src) in LOADS.items():
        print("  %-45s %6.1f mA x %3.0f%% = %5.1f mA   %s" % (name, i * 1e3, d * 100, i * d * 1e3, src))
    print("  average %.0f mA, everything on at once %.0f mA, with a Wi-Fi peak %.0f mA"
          % (avg * 1e3, pk * 1e3, (pk - 0.0813 + WIFI_PEAK) * 1e3))
    print("  battery current at 7.4 V: %.0f mA, life on %d mAh (80%% used): %.1f h"
          % (battery_current(avg, 7.4) * 1e3, BATT_MAH, battery_life_h()))
    print("REGULATOR HEAT")
    for label, i in (("average", avg), ("all on", pk), ("Wi-Fi peak held", pk - 0.0813 + WIFI_PEAK)):
        p, dt = buck_heat(i)
        print("  %-16s buck loses %.2f W, %3.0f C above air.   An LDO from 8.4 V would lose %.2f W"
              % (label, p, dt, (V_FULL - 0.35 - V33) * i))
    di = V33 * (V_FULL - V33) / (V_FULL * 3.9e-6 * 1.1e6)
    print("  inductor ripple at 8.4 V: %.2f A peak to peak, output ripple about %.1f mV with 20 uF left after DC bias (ASSUMED)"
          % (di, di / (8 * 1.1e6 * 20e-6) * 1e3))
    print("DEPLOYMENT")
    for v in (V_EMPTY, V_FULL):
        print("  %.1f V: " % v + ", ".join("%.2f A into %.1f ohm" % (igniter_current(v, r), r) for r in R_MATCH))
    worst = igniter_current(V_EMPTY, R_MATCH[2])
    print("  lowest %.2f A is %.1f times the %.2f A all-fire current" % (worst, worst / I_ALLFIRE, I_ALLFIRE))
    i = igniter_current(V_FULL, R_MATCH[0])
    p = i * i * RDS_N * HOT
    print("  MOSFET at %.1f A: %.2f W, %.0f C rise if held on forever" % (i, p, p * THETA_N))
    short = igniter_current(V_FULL, 0.0)
    p = short ** 2 * RDS_N * HOT
    print("  igniter shorted after firing: %.0f A, MOSFET %.1f W, %.0f C if held on, so the pulse must be short" % (short, p, p * THETA_N))
    print("CONTINUITY CHECK")
    ic = continuity_current()
    print("  %.0f uA at 8.4 V, %.0f times below the 40 mA test limit, %.0f times below the 0.30 A no-fire current"
          % (ic * 1e6, I_TEST / ic, I_NOFIRE / ic))
    print("  if the 100k resistor shorts: %.0f uA" % (continuity_current(r_top=0) * 1e6))
    print("  ADC reads %.2f V at 8.4 V" % (V_FULL * R_BOT / (R_TOP + R_BOT)))
    print("BOOT")
    print("  gate sits at %.2f V if an ESP32 internal pull-up is on by mistake, threshold is %.1f V minimum" % (boot_gate_voltage(), VTH_MIN))
    print("HOLD-UP on C2 (100 uF)")
    for v in (V_EMPTY, V_FULL):
        print("  battery drops out at %.1f V: %.1f ms at average load, %.1f ms with everything on" % (v, holdup_ms(v - 0.35, avg), holdup_ms(v - 0.35, pk)))
    print("COPPER")
    print("  IPC-2221 width for %.1f A steady, 20 C rise, 1 oz outer: %.1f mm" % (i, ipc2221_width(i)))
    t = fuse_time(short, 2.6, rise=60)
    print("  2.6 mm of 1 oz copper at %.0f A warms by 60 C in %.0f ms with no cooling, which sets the 100 ms pulse limit" % (short, t * 1e3))


if __name__ == "__main__":
    main()
