"""Checks on the finished board that KiCad's own rule check does not cover.

Reads build/board.json, which export_board.py makes from the .kicad_pcb file.
"""
import json
import math
import os
import sys

import cv2
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "calc"))
import budget as B
import rf_trace as RF

d, pads, failures = {}, [], []
LAYERS = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]
THICK = {"F.Cu": 35e-6, "B.Cu": 35e-6, "In1.Cu": 15.2e-6, "In2.Cu": 15.2e-6}       # m, JLC04161H-7628
RHO = 1.72e-8 * (1 + 0.0039 * 40)                                                  # ohm m, copper at 60 C


def load(board):
    d.clear()
    d.update(board)
    pads[:] = board["pads"]


def check(text, ok):
    print("  %s  %s" % ("ok  " if ok else "FAIL", text))
    if not ok:
        failures.append(text)


def pad(ref, pin):
    return [p for p in pads if p["ref"] == ref and p["pin"] == pin]


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def decoupling():
    print("Decoupling capacitor to pin, centre to centre")
    for cap, ref, pin, limit in (("C8", "U3", "2", 3.5), ("C14", "U4", "5", 2.5), ("C15", "U4", "8", 2.5), ("C17", "U5", "10", 2.5),
                                 ("C18", "U5", "1", 2.5), ("C19", "U6", "1", 2.5), ("C20", "U6", "6", 2.5), ("C22", "U7", "8", 3.0),
                                 ("C23", "U8", "13", 3.5), ("C3", "U1", "3", 3.0), ("C4", "U1", "6", 2.5), ("C27", "Q2", "4", 2.5), ("C28", "Q3", "4", 2.5)):
        m = min(dist(a["at"], b["at"]) for a in pad(cap, "1") for b in pad(ref, pin))
        same = pad(cap, "1")[0]["net"] == pad(ref, pin)[0]["net"]
        check("%s to %s pin %s: %.1f mm (limit %.1f)" % (cap, ref, pin, m, limit), same and m <= limit)


PX = 0.05          # mm per cell in the copper resistance solve


def raster(net):
    """Copper of one net as one image per layer."""
    x0, y0, x1, y1 = 100, 100, 200, 150
    shape = (int((y1 - y0) / PX), int((x1 - x0) / PX))
    conv = lambda pts: np.array([[(x - x0) / PX, (y - y0) / PX] for x, y in pts]).round().astype(np.int32)
    img = {l: np.zeros(shape, np.uint8) for l in LAYERS}

    def fill(layer, polys):
        for p in polys:
            one = np.zeros(shape, np.uint8)
            cv2.fillPoly(one, [conv(p["outer"])], 1)
            for h in p["holes"]:
                cv2.fillPoly(one, [conv(h)], 0)
            img[layer] |= one

    for z in d["zones"]:
        if z["net"] == net:
            fill(z["layer"], z["polys"])
    for p in pads:
        if p["net"] == net:
            for l, polys in p["shapes"].items():
                fill(l, polys)
    for t in d["tracks"]:
        if t["net"] == net:
            a, b = conv([t["a"], t["b"]])
            cv2.line(img[t["layer"]], tuple(int(v) for v in a), tuple(int(v) for v in b), 1, max(1, round(t["w"] / PX)))
    return img, conv


def resistance(net, src, dst, step=2):
    """Solve the copper of a net as a sheet of resistors. src and dst are lists of pads. Returns ohm and the peak A/mm per amp."""
    img, conv = raster(net)
    img = {l: v[step // 2::step, step // 2::step] for l, v in img.items()}        # cell centres
    h, w = img["F.Cu"].shape
    cell = PX * step
    idx, n = {}, 0
    for l in LAYERS:
        idx[l] = np.full((h, w), -1)
        m = img[l] > 0
        idx[l][m] = np.arange(n, n + m.sum())
        n += int(m.sum())
    R, C, G = [], [], []
    links = []
    for l in LAYERS:
        g = THICK[l] / RHO                       # one square of sheet
        for a, b in ((idx[l][:, :-1], idx[l][:, 1:]), (idx[l][:-1], idx[l][1:])):
            ok = (a >= 0) & (b >= 0)
            links.append((a[ok], b[ok], g))
    cellof = lambda at: (int((at[1] - 100) / cell), int((at[0] - 100) / cell))
    plated = [(v["at"], v["drill"]) for v in d["vias"] if v["net"] == net] + [(p["at"], 1.2) for p in pads if p["net"] == net and p["hole"]]
    for at, drill in plated:
        r, c = cellof(at)
        g = math.pi * drill * 1e-3 * 20e-6 / (RHO * 0.5e-3)      # 20 um plating, about 0.5 mm between layers
        have = [idx[l][r, c] for l in LAYERS if idx[l][r, c] >= 0]
        for a, b in zip(have, have[1:]):
            links.append((np.array([a]), np.array([b]), g))
    for a, b, g in links:
        g = np.full(len(a), g)
        R += [a, b, a, b]; C += [a, b, b, a]; G += [g, g, -g, -g]
    M = sp.csr_matrix((np.concatenate(G), (np.concatenate(R), np.concatenate(C))), shape=(n, n))

    def nodes(plist):
        out = set()
        for p in plist:
            for l, polys in p["shapes"].items():
                one = np.zeros((h * step, w * step), np.uint8)
                for q in polys:
                    cv2.fillPoly(one, [conv(q["outer"])], 1)
                one = one[step // 2::step, step // 2::step]
                hit = idx[l][(one > 0) & (idx[l] >= 0)]
                out.update(hit.tolist())
        return np.array(sorted(out))

    s, t = nodes(src), nodes(dst)
    # keep only copper that the source reaches
    _, lab = sp.csgraph.connected_components(M, directed=False)
    if not set(lab[s]) & set(lab[t]):
        return float("inf"), float("inf")
    keep = np.isin(lab, np.unique(lab[s]))
    v = np.zeros(n)
    v[s] = 1.0
    fixed = np.zeros(n, bool)
    fixed[s] = fixed[t] = True
    free = keep & ~fixed
    v[free] = spsolve(M[free][:, free].tocsc(), -M[free][:, fixed] @ v[fixed])
    amps = float((M @ v)[s].sum())
    peak = 0.0
    for l in LAYERS:
        V = np.full((h, w), np.nan)
        V[idx[l] >= 0] = v[idx[l][idx[l] >= 0]]
        g = THICK[l] / RHO
        jx, jy = np.nan_to_num(np.diff(V, axis=1)) * g, np.nan_to_num(np.diff(V, axis=0)) * g
        j = np.hypot(jx[:-1], jy[:, :-1]) / cell / amps / THICK[l] * 35e-6      # scaled to 35 um copper
        core = cv2.blur(j, (int(round(1.0 / cell)),) * 2)                       # averaged over 1 mm, ignores corner points
        peak = max(peak, float(core.max()))
    return 1 / amps, peak


def igniter_path():
    print("Igniter current path, copper only")
    q1_s, q1_d = [p for n in "123" for p in pad("Q1", n)], pad("Q1", "5")
    total = {"drogue": 0.0, "main": 0.0}
    amps = B.igniter_current(B.V_FULL, B.R_MATCH[0])
    legs = [("BAT_IN", pad("J1", "2"), q1_d, "both"), ("VBAT", q1_s, pad("J2", "2"), "both"),
            ("PYRO_V", pad("J2", "1"), pad("J3", "2"), "drogue"), ("PYRO_V", pad("J2", "1"), pad("J4", "2"), "main"),
            ("DROGUE_N", pad("J3", "1"), pad("Q2", "5"), "drogue"), ("MAIN_N", pad("J4", "1"), pad("Q3", "5"), "main"),
            ("GND", [p for n in "123" for p in pad("Q2", n)], pad("J1", "1"), "drogue"),
            ("GND", [p for n in "123" for p in pad("Q3", n)], pad("J1", "1"), "main")]
    for net, a, b, who in legs:
        r, j = resistance(net, a, b)
        width = 1 / j if j else 0                 # width of 35 um copper that would carry the same peak density
        rise = heating(j * amps)
        check("%-8s %s: %.2f mohm, busiest spot acts like %.1f mm of 1 oz copper, %.0f C rise in a 100 ms pulse at %.1f A"
              % (net, who, r * 1e3, width, rise, amps), r < 2.5e-3 and rise < 20)
        for k in total:
            if who in (k, "both"):
                total[k] += r
        short = B.igniter_current(B.V_FULL, 0)
        rs = heating(j * short)
        check("%-8s %s: %.0f C rise in 100 ms at the %.0f A shorted igniter current" % (net, who, rs, short), rs < 100)
    for k, r in total.items():
        check("board resistance in the %s loop %.1f mohm, the budget uses %.0f" % (k, r * 1e3, B.R_BOARD * 1e3), r <= B.R_BOARD)


def heating(j_a_per_mm, seconds=0.1):
    """Temperature rise with no cooling, for a sheet current in A per mm of 35 um copper."""
    j = j_a_per_mm / 1e-3 / 35e-6
    return RHO * j * j * seconds / (8960 * 385)


def antenna():
    print("Antenna trace")
    tr = [t for t in d["tracks"] if t["net"] in ("RF_MOD", "RF_ANT")]
    widths = {round(t["w"], 3) for t in tr}
    check("width %s mm, calculated %.2f mm" % (sorted(widths), RF.WIDTH), widths == {RF.WIDTH})
    check("all on the top layer", {t["layer"] for t in tr} == {"F.Cu"})
    z, _ = RF.field_solver(RF.WIDTH)
    check("impedance %.1f ohm from the field solver, 50 +/- 5 allowed" % z, 45 <= z <= 55)
    img, conv = raster("GND")
    main_run = [t for t in tr if abs(t["a"][0] - 154) < 0.01 and abs(t["b"][0] - 154) < 0.01]
    gaps, under = [], []
    for y in np.arange(105.7, 108.3, 0.1):
        r, c = int((y - 100) / PX), int(54 / PX)
        row = img["F.Cu"][r]
        for s in (1, -1):
            k = next((i for i in range(1, 60) if row[c + s * i]), None)
            if k:
                gaps.append(k * PX - RF.WIDTH / 2)
        under.append(img["In1.Cu"][r, c - 10:c + 11].all())
    check("solid ground on the layer below the trace", all(under))
    if gaps:
        check("nearest ground on the same layer %.2f mm, calculation used %.2f" % (min(gaps), RF.GAP), min(gaps) >= RF.GAP - 0.06)
    length = sum(dist(t["a"], t["b"]) for t in main_run)
    check("length %.1f mm, short against the 189 mm wavelength" % length, length < 189 / 20)
    pad_gnd = img["In1.Cu"][int(2.8 / PX), int(54 / PX)]
    check("no inner ground under the wide SMA pad", not pad_gnd)
    n = sum(1 for v in d["vias"] if v["net"] == "GND" and dist(v["at"], (154, 106.5)) < 4)
    check("%d ground vias within 4 mm of the trace" % n, n >= 6)
    left = [t for t in d["tracks"] if min(t["a"][0], t["b"][0]) < 106.0] + [v for v in d["vias"] if v["at"][0] < 106.0]
    check("no copper in the ESP32 antenna strip", not left)


def widths():
    print("Track widths")
    for net, load in (("VSYS", 0.6), ("VBUS", 0.6), ("SW", 0.8)):
        w = [t["w"] for t in d["tracks"] if t["net"] == net]
        need = B.ipc2221_width(load, 10)
        if w:
            check("%s narrowest track %.2f mm, IPC-2221 needs %.2f mm for %.1f A and 10 C" % (net, min(w), need, load), min(w) >= need)
    sizes = {(round(v["d"], 2), round(v["drill"], 2)) for v in d["vias"]}
    check("via sizes %s" % sorted(sizes), all(b >= 0.3 and a - b >= 0.26 for a, b in sizes))


def bus():
    print("SPI bus loading")
    line_z, eeff = RF.field_solver(0.2, 0.2)
    c_mm = math.sqrt(eeff) / (RF.C0 * line_z) * 1e-3
    for prefix, devices, clock in (("SENS", 3, 5e6), ("MEM", 2, 20e6)):
        for sig in ("SCK", "MOSI", "MISO"):
            net = prefix + "_" + sig
            length = sum(dist(t["a"], t["b"]) for t in d["tracks"] if t["net"] == net)
            c = length * c_mm + devices * 10e-12 + 2e-12            # 10 pF per chip is ASSUMED, ESP32 pin is 2 pF (DS)
            rise = 2.2 * 33 * c                                     # 33 ohm driver is ASSUMED
            check("%-9s %3.0f mm, %3.0f pF, rise about %.1f ns, half period at %.0f MHz is %.0f ns"
                  % (net, length, c * 1e12, rise * 1e9, clock / 1e6, 0.5e9 / clock), c < 100e-12 and rise < 0.25 / clock)


if __name__ == "__main__":
    load(json.load(open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build", "board.json"))))
    for f in (decoupling, igniter_path, antenna, widths, bus):
        f()
    print("layout: %s" % ("%d checks FAILED" % len(failures) if failures else "all checks passed"))
    sys.exit(1 if failures else 0)
