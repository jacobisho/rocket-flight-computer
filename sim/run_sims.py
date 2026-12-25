"""ngspice checks of the deployment channel and the battery input.

Writes one netlist per case into build/sim, runs ngspice, checks the numbers and saves plots in docs/.
Exit code is not zero if a check fails.
--break pulldown   removes the gate pull-down and capacitor (R8, C27), the boot check must then fail
--break reverse    replaces Q1 with a wire, the reversed battery check must then fail
"""
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
OUT = os.path.join(ROOT, "build", "sim")
sys.path.insert(0, os.path.join(ROOT, "calc"))
import budget as B

BREAK = sys.argv[sys.argv.index("--break") + 1] if "--break" in sys.argv else ""
failures = []

# MOSFET models fitted to datasheet numbers. CSD16327Q3: 5.0 mohm at 3 V and 3.4 mohm at 8 V set Kp and Rd,
# and the model then gives 4.0 mohm at 4.5 V, which is the third datasheet value. DMP3013SFV: 11 mohm at 4.5 V, 8 mohm at 10 V.
MODELS = """
.model NPYRO VDMOS(Vto={vto} Kp=255 Rd=2.82m Rg=1.4 Cgdmax=300p Cgdmin=50p Cgs=970p Cjo=690p Is=1n Rb=5m BV=27 IBV=250u ksubthres=0.035)
.model PREV VDMOS(pchan Vto=-2 Kp=92 Rd=6.6m Rg=15 Cgdmax=600p Cgdmin=230p Cgs=1440p Cjo=70p Is=1n Rb=10m BV=30)
.model SS34 D(Is=2u N=1.05 Rs=40m Cjo=250p BV=40)
.model TVS10 D(Is=1n N=1.2 Rs=80m Cjo=600p BV=11.7 IBV=1m)
"""


def run(name, body, tran, signals, vto=1.2):
    os.makedirs(OUT, exist_ok=True)
    data = os.path.join(OUT, name + ".txt")
    deck = "* %s\n%s\n%s\n.options reltol=1e-3 abstol=1e-9 method=gear\n.control\nset wr_singlescale\ntran %s\nwrdata %s %s\nquit\n.endc\n.end\n" % (
        name, MODELS.format(vto=vto), body, tran, data, " ".join(signals))
    path = os.path.join(OUT, name + ".cir")
    open(path, "w").write(deck)
    if os.path.exists(data):
        os.remove(data)
    p = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, timeout=300)
    if not os.path.exists(data):
        raise SystemExit("ngspice failed on %s\n%s" % (name, (p.stdout + p.stderr)[-1500:]))
    a = np.loadtxt(data)
    return dict(zip(["t"] + signals, a.T))


def check(text, ok):
    print("  %s  %s" % ("ok  " if ok else "FAIL", text))
    if not ok:
        failures.append(text)


# Battery, arming switch, igniter and Q2 as wired on the board. The igniter opens after t_open.
def channel(vbat, gate_drive, arm, igniter, t_open=None, pulldown=True):
    opening = "PWL(0 1 %g 1 %g 0)" % (t_open, t_open + 20e-6) if t_open else "DC 1"
    return """
Vbat bat 0 {vbat}
Rbat bat a {rb}
Lbat a vbat 0.2u
Sarm vbat pyro arm 0 SWARM
.model SWARM SW(Vt=0.5 Vh=0 Ron={rarm} Roff=1e9)
Varm arm 0 {arm}
Rled pyro led 2.2k
Vled led 0 1.8
Rat pyro as 100k
Rab as 0 33k
Cas as 0 100n
Vopen op 0 {opening}
Sign pyro m op 0 SWIGN
.model SWIGN SW(Vt=0.5 Vh=0 Ron={rm} Roff=1e9)
Lead m m2 1u
Rlead m2 drain {rl}
Vsense drain d 0
M1 d g 0 NPYRO
Rtop d cont 100k
Rbot cont 0 33k
Cc cont 0 100n
{gate_drive}
Rg pin g 100
{pd}
""".format(vbat=vbat, rb=B.R_BATT, rarm=B.R_ARM, arm=arm, opening=opening, rm=igniter, rl=B.R_LEADS,
           gate_drive=gate_drive, pd="Rpd g 0 4.7k\nCg g 0 10n" if pulldown else "* R8 and C27 removed")


ARM_ON = "PWL(0 0 1m 0 1.001m 1)"
FIRE = "Vpin pin 0 PWL(0 0 5m 0 5.0001m 3.3 25m 3.3 25.0001m 0)\n"


def deploy():
    print("Firing a 1 ohm igniter that burns open 10 ms into the pulse")
    res = {}
    for v in (B.V_EMPTY, B.V_FULL):
        r = run("fire_%.0f" % (v * 10), channel(v, FIRE, ARM_ON, 1.0, 15e-3), "2u 32m 0 2u",
                ["v(g)", "v(d)", "i(vsense)", "v(cont)", "v(pyro)"])
        t, i = r["t"], r["i(vsense)"]
        fire = (t > 8e-3) & (t < 14e-3)
        amps = i[fire].mean()
        calc = B.igniter_current(v, 1.0)
        check("%.1f V battery: igniter current %.2f A simulated, %.2f A by hand (within 5%%)" % (v, amps, calc), abs(amps / calc - 1) < 0.05)
        check("%.1f V battery: at least 2 times the %.2f A all-fire current" % (v, B.I_ALLFIRE), amps > 2 * B.I_ALLFIRE)
        check("%.1f V battery: drain peak %.1f V stays under the 25 V rating" % (v, r["v(d)"].max()), r["v(d)"].max() < 25)
        rds = r["v(d)"][fire].mean() / amps
        check("%.1f V battery: MOSFET on resistance %.1f mohm, datasheet 5.0 typical and 6.5 max at 3 V" % (v, rds * 1e3), rds < 6.5e-3)
        res[v] = r
    # continuity readings need time to settle through 25k and 100n
    r1 = run("cont_present", channel(8.4, "Vpin pin 0 0", ARM_ON, 1.0), "20u 40m", ["v(cont)", "i(vsense)", "v(as)"])
    r2 = run("cont_open", channel(8.4, "Vpin pin 0 0", ARM_ON, 1e9), "20u 40m", ["v(cont)", "i(vsense)", "v(as)"])
    check("continuity pin: %.2f V with igniter, %.3f V without" % (r1["v(cont)"][-1], r2["v(cont)"][-1]),
          r1["v(cont)"][-1] > 1.9 and r2["v(cont)"][-1] < 0.1)
    i = r1["i(vsense)"][-1]
    check("continuity current through the igniter %.0f uA, by hand %.0f uA" % (i * 1e6, B.continuity_current() * 1e6),
          abs(i / B.continuity_current() - 1) < 0.02 and i < B.I_TEST / 100)
    print("Igniter shorts after firing (0 ohm), 8.4 V")
    r = run("shorted", channel(8.4, FIRE, ARM_ON, 0.001), "2u 32m 0 2u", ["v(g)", "v(d)", "i(vsense)", "v(vbat)"])
    t = r["t"]
    hold = (t > 8e-3) & (t < 24e-3)
    amps, bus = r["i(vsense)"][hold].mean(), r["v(vbat)"][hold].min()
    check("%.0f A flows, battery bus stays at %.1f V, buck needs %.1f V plus the diode" % (amps, bus, B.BUCK_VMIN), bus > B.BUCK_VMIN + 0.5)
    check("drain peak at turn off %.1f V. Above 25 V the MOSFET goes into avalanche, energy %.2f mJ of 125 mJ allowed"
          % (r["v(d)"].max(), 0.5 * 1.2e-6 * amps ** 2 * 1e3), 0.5 * 1.2e-6 * amps ** 2 < 0.0125)
    return res


def boot():
    print("Power up with the ESP32 pin floating, arming switch closes at 1 ms in 1 us")
    pd = BREAK != "pulldown"
    out = {}
    for label, drive in (("pin floating", "Rpin pin 0 1e9\n"),
                         ("internal 45k pull-up left on", "Vio io 0 PWL(0 0 0.1m 3.3)\nRpu io pin 45k\n")):
        r = run("boot_" + ("float" if "float" in label else "pullup"),
                channel(8.4, drive, ARM_ON, 1.0, pulldown=pd), "1u 8m 0 1u", ["v(g)", "i(vsense)", "v(pyro)"], vto=B.VTH_MIN)
        out[label] = r
        t = r["t"]
        inrush = (t > 0.99e-3) & (t < 1.1e-3)
        steady = r["i(vsense)"][t > 2e-3].max()
        check("%s: gate peak %.2f V, below the %.1f V lowest threshold" % (label, r["v(g)"].max(), B.VTH_MIN), r["v(g)"].max() < B.VTH_MIN)
        check("%s: steady igniter current %.0f uA, under 1%% of the 0.30 A no-fire current" % (label, steady * 1e6), steady < 0.01 * B.I_NOFIRE)
        i2t = np.trapezoid(r["i(vsense)"][inrush] ** 2, t[inrush])
        out[label + " i2t"] = i2t
        check("%s: charging pulse at arming %.2f A peak, energy in 1 ohm %.2g mJ" % (label, r["i(vsense)"][inrush].max(), i2t * 1e3), i2t < 1e-4)
    return out


def source(vbat, extra, load, cap=100e-6):
    q = "Rshort batin vbat 1m" if BREAK == "reverse" else "M1 batin g1 vbat PREV\nR1 g1 0 10k"
    return """
{vbat}
Rb b a {rb}
Lb a batin 0.3u
{q}
D1 0 vbat TVS10
D2 vbat vsys SS34
C2 vsys c2 {cap}
Rc2 c2 0 50m
C3 vsys 0 8u
Bbuck vsys 0 I = {load} * 0.5 * (1 + tanh((v(vsys) - 3.6) * 20)) / max(v(vsys), 1)
{extra}
""".format(vbat=vbat, rb=B.R_BATT, q=q, extra=extra, load=load, cap=cap)


def power_input():
    print("Battery input")
    p_peak = B.V33 * B.peak_load() / B.BUCK_EFF
    p_avg = B.V33 * B.average_load() / B.BUCK_EFF
    r = run("plug_in", source("Vb b 0 PWL(0 0 10u 0 11u 8.4)", "", p_peak), "0.1u 3m 0 0.1u", ["v(vbat)", "v(vsys)", "v(batin)", "i(vb)"])
    check("plugging in 8.4 V: bus peak %.1f V, below the 30 V MOSFET rating" % r["v(vbat)"].max(), r["v(vbat)"].max() < 20)
    check("settles at VSYS %.2f V" % r["v(vsys)"][-1], 7.7 < r["v(vsys)"][-1] < 8.3)
    print("    inrush peak %.0f A" % -r["i(vb)"].min())
    plug = r
    # Reversed battery with the arming switch closed and both parts of a channel in place.
    ign = "Rm vbat m %g\nM2 m g2 0 NPYRO\nRpd g2 0 4.7k\nCg2 g2 0 10n" % (1.0 + B.R_LEADS + B.R_ARM)
    r = run("reversed", source("Vb b 0 PWL(0 0 1m -8.4)", ign, 0), "5u 5m", ["v(vbat)", "v(vsys)", "i(vb)", "v(m)"])
    iign = np.abs((r["v(vbat)"] - r["v(m)"]) / (1.0 + B.R_LEADS + B.R_ARM)).max()
    check("reversed battery, armed: igniter current %.2g A, no-fire is 0.30 A" % iign, iign < 0.01 * B.I_NOFIRE)
    check("reversed battery: bus goes no lower than %.2f V" % r["v(vbat)"].min(), r["v(vbat)"].min() > -0.3)
    rev = r
    # Battery contact opens for a moment.
    hold = {}
    for label, p, i33 in (("average", p_avg, B.average_load()), ("everything on", p_peak, B.peak_load())):
        body = source("Vb b0 0 8.4\nSb b0 b sw 0 SWB\n.model SWB SW(Vt=0.5 Vh=0 Ron=1m Roff=1e8)\nVsw sw 0 PWL(0 1 5m 1 5.001m 0)", "", p)
        r = run("dropout_" + label.split()[0], body, "2u 20m 0 5u", ["v(vsys)"])
        t, v = r["t"], r["v(vsys)"]
        v0 = v[(t > 4.5e-3) & (t < 4.99e-3)].mean()
        ms = (t[(t > 5e-3) & (v < B.BUCK_VMIN)][0] - 5e-3) * 1e3
        calc = B.holdup_ms(v0, i33, 108e-6)
        check("battery contact opens, %s load: rail survives %.1f ms, by hand %.1f ms (within 15%%)" % (label, ms, calc), abs(ms / calc - 1) < 0.15)
        hold[label] = (r, ms)
    return plug, rev, hold


def plots(fire, bt, plug, hold):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3, "axes.spines.top": False, "axes.spines.right": False})
    blue, red, grey = "#2a6fbb", "#c8452f", "#666666"
    fig, ax = plt.subplots(2, 2, figsize=(10, 6))
    a = ax[0, 0]
    for v, c in ((B.V_FULL, blue), (B.V_EMPTY, red)):
        a.plot(fire[v]["t"] * 1e3, fire[v]["i(vsense)"], color=c, label="%.1f V battery" % v)
    a.axhline(B.I_ALLFIRE, color=grey, ls="--", lw=1)
    a.text(20, B.I_ALLFIRE + 0.15, "all-fire 0.60 A", color=grey)
    a.set(title="Firing: 1 ohm igniter burns open at 15 ms", xlabel="time (ms)", ylabel="igniter current (A)", xlim=(3, 27))
    a.legend(frameon=False)
    a = ax[0, 1]
    for (k, c) in (("pin floating", blue), ("internal 45k pull-up left on", red)):
        a.plot(bt[k]["t"] * 1e3, bt[k]["v(g)"], color=c, label=k)
    a.axhline(B.VTH_MIN, color=grey, ls="--", lw=1)
    a.text(4.5, B.VTH_MIN + 0.02, "lowest turn-on threshold 0.9 V", color=grey)
    a.set(title="Boot: MOSFET gate while the ESP32 pin floats", xlabel="time (ms)", ylabel="gate voltage (V)", ylim=(-0.1, 1.2))
    a.legend(frameon=False, loc="center right")
    a = ax[1, 0]
    a.plot(plug["t"] * 1e3, plug["v(vbat)"], color=blue, label="VBAT")
    a.plot(plug["t"] * 1e3, plug["v(vsys)"], color=red, label="VSYS")
    a.set(title="Plugging in a full battery", xlabel="time (ms)", ylabel="volts", xlim=(0, 1))
    a.legend(frameon=False)
    a = ax[1, 1]
    for (k, (r, ms)), c in zip(hold.items(), (blue, red)):
        a.plot(r["t"] * 1e3, r["v(vsys)"], color=c, label="%s, lasts %.1f ms" % (k, ms))
    a.axhline(B.BUCK_VMIN, color=grey, ls="--", lw=1)
    a.text(5.2, B.BUCK_VMIN - 0.55, "buck minimum 3.8 V", color=grey)
    a.set(title="Battery contact opens at 5 ms", xlabel="time (ms)", ylabel="VSYS (V)", xlim=(4, 12), ylim=(2, 9))
    a.legend(frameon=False)
    fig.suptitle("ngspice simulation, not measured", fontsize=9, color=grey)
    fig.tight_layout()
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    fig.savefig(os.path.join(ROOT, "docs", "simulation.png"), dpi=130)


if __name__ == "__main__":
    f, b, (pl, rv, h) = deploy(), boot(), power_input()
    if not BREAK:
        plots(f, b, pl, h)
    print("simulation: %s" % ("%d checks FAILED" % len(failures) if failures else "all checks passed"))
    sys.exit(1 if failures else 0)
