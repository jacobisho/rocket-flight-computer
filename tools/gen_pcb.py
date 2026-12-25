"""Write the unrouted board from design.py: placement, outline, pours, hand drawn copper and plane vias.

Run with the Python that ships inside KiCad.
"""
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew
import design as D
from ids import symbol_uuid
from sexp import find, find1, parse

HW = os.path.join(HERE, "..", "hardware")
BUILD = os.path.join(HERE, "..", "build")
OUT = os.path.join(HW, D.PROJECT + ".kicad_pcb")
STOCK = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/"
KCLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
MM, TO = pcbnew.FromMM, pcbnew.ToMM
LAYER = {"F.Cu": pcbnew.F_Cu, "In1.Cu": pcbnew.In1_Cu, "In2.Cu": pcbnew.In2_Cu, "B.Cu": pcbnew.B_Cu}
RF_WIDTH = 0.34      # from calc/rf_trace.py
VIA, DRILL = 0.6, 0.3


def V(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def size(v):
    return pcbnew.VECTOR2I(MM(v), MM(v))


board = pcbnew.BOARD()
board.SetCopperLayerCount(4)
board.GetDesignSettings().SetBoardThickness(MM(D.BOARD["thickness"]))

# ---- nets come from the schematic, then get compared with design.py
os.makedirs(BUILD, exist_ok=True)
netfile = os.path.join(BUILD, D.PROJECT + ".net")
subprocess.check_call([KCLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", netfile,
                       os.path.join(HW, D.PROJECT + ".kicad_sch")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
nl = parse(open(netfile).read())
pad_net, netinfo = {}, {}
for n in find(find1(nl, "nets"), "net"):
    name = find1(n, "name")[1]
    netinfo[name] = pcbnew.NETINFO_ITEM(board, name)
    board.Add(netinfo[name])
    for node in find(n, "node"):
        pad_net[(find1(node, "ref")[1], find1(node, "pin")[1])] = name
for name, conns in D.nets().items():
    got = {pad_net.get(k, "").lstrip("/") for k in conns}
    if got != {name}:
        raise SystemExit("schematic and design.py disagree on %s: %s" % (name, got))
comp_fields = {}
for c in find(find1(nl, "components"), "comp"):
    f = {}
    if find1(c, "description"):
        f["Description"] = find1(c, "description")[1]
    for fld in find(find1(c, "fields") or [], "field"):
        if len(fld) > 2:
            f[find1(fld, "name")[1]] = fld[2]
    if find1(c, "datasheet"):
        f["Datasheet"] = find1(c, "datasheet")[1]
    comp_fields[find1(c, "ref")[1]] = f


def net(n):
    return netinfo[n if n in netinfo else "/" + n]


# ---- footprints
SILK = list(D.SILK)
SPOKE = {"J1": 2.0, "J2": 1.5, "J3": 1.5, "J4": 1.5}      # wide thermal spokes on the igniter current path
for p in D.PARTS:
    libname, name = p["fp"].split(":")
    fp = pcbnew.FootprintLoad(os.path.join(HW, libname + ".pretty") if libname == D.PROJECT
                              else STOCK + libname + ".pretty", name)
    if fp is None:
        raise SystemExit("footprint not found: " + p["fp"])
    fp.SetFPID(pcbnew.LIB_ID(libname, name))
    fp.SetReference(p["ref"])
    board.Add(fp)
    x, y, rot = p["pcb"]
    fp.SetPosition(V(x, y))
    fp.SetOrientationDegrees(rot)
    fp.SetValue(p["value"])
    fp.SetPath(pcbnew.KIID_PATH("/" + symbol_uuid(p["ref"])))
    fp.Value().SetVisible(False)
    fp.SetExcludedFromBOM(not p.get("in_bom", True))
    fp.SetDNP(p.get("dnp", False))
    for k, v in comp_fields.get(p["ref"], {}).items():
        if k in ("Reference", "Value", "Footprint"):
            continue
        new = not fp.HasField(k)
        fld = pcbnew.PCB_FIELD(fp, -1, k) if new else fp.GetField(k)
        fld.SetText(v)
        fld.SetVisible(False)
        fld.SetLayer(pcbnew.F_Fab)
        if new:
            fp.Add(fld)
    for pad in fp.Pads():
        key = (p["ref"], pad.GetNumber())
        if key in pad_net:
            pad.SetNet(netinfo[pad_net[key]])
        if p["ref"] in SPOKE:
            pad.SetLocalThermalSpokeWidthOverride(MM(SPOKE[p["ref"]]))
        if p["ref"] == "J5" and pad.GetNumber() == "SH":
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    t = fp.Reference()
    t.SetTextSize(size(0.7))
    t.SetTextThickness(MM(0.11))
    if p["ref"][0] == "H":
        t.SetVisible(False)
        fp.SetExcludedFromPosFiles(True)
    if p["ref"].startswith("TP"):
        t.SetVisible(False)
        fp.SetExcludedFromPosFiles(True)
        SILK.append((D.TP_SILK.get(p["value"], p["value"]), x, y - 1.55, 0, 0.65))

# ---- outline
b = D.BOARD
X0, Y0, X1, Y1, RAD = b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"], b["r"]


def edge(shape, *pts):
    s = pcbnew.PCB_SHAPE(board, shape)
    if shape == pcbnew.SHAPE_T_SEGMENT:
        s.SetStart(pts[0]); s.SetEnd(pts[1])
    else:
        s.SetArcGeometry(*pts)
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(MM(0.05))
    board.Add(s)


for a, c in (((X0 + RAD, Y0), (X1 - RAD, Y0)), ((X1, Y0 + RAD), (X1, Y1 - RAD)),
             ((X1 - RAD, Y1), (X0 + RAD, Y1)), ((X0, Y1 - RAD), (X0, Y0 + RAD))):
    edge(pcbnew.SHAPE_T_SEGMENT, V(*a), V(*c))
for cx, cy, a0 in ((X1 - RAD, Y0 + RAD, 270), (X1 - RAD, Y1 - RAD, 0), (X0 + RAD, Y1 - RAD, 90), (X0 + RAD, Y0 + RAD, 180)):
    edge(pcbnew.SHAPE_T_ARC, *[V(cx + RAD * math.cos(math.radians(a)), cy + RAD * math.sin(math.radians(a)))
                               for a in (a0, a0 + 45, a0 + 90)])


# ---- zones
def zone(pts, layers, netname=None, name="", priority=0, clearance=0.2, solid=False, tracks_ok=False):
    z = pcbnew.ZONE(board)
    ls = pcbnew.LSET()
    for l in layers:
        ls.AddLayer(LAYER[l])
    z.SetLayerSet(ls)
    z.Outline().NewOutline()
    for x, y in pts:
        z.Outline().Append(MM(x), MM(y))
    z.SetZoneName(name)
    if netname is None:
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(not tracks_ok); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    else:
        z.SetNet(net(netname))
        z.SetAssignedPriority(priority)
        z.SetMinThickness(MM(0.2))
        z.SetLocalClearance(MM(clearance))
        z.SetThermalReliefGap(MM(0.25))
        z.SetThermalReliefSpokeWidth(MM(0.4))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
    board.Add(z)


full = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
zone(full, ["In1.Cu"], "GND", "GND_PLANE")
zone([(X0, Y0), (183, Y0), (183, Y1), (X0, Y1)], ["In2.Cu"], "+3V3", "3V3_PLANE", 1)
zone(full, ["In2.Cu"], "GND", "GND_IN2")
zone(full, ["F.Cu"], "GND", "GND_TOP")
zone(full, ["B.Cu"], "GND", "GND_BOT")
for i, (n, layers, pts, name) in enumerate(D.POURS):
    zone(pts, layers, n, name, 10 + i, 0.25, solid=True)
# No inner copper under the 1.5 mm wide SMA pad, otherwise the pad acts as a capacitor to ground.
zone([(152.9, 100), (155.1, 100), (155.1, 105.5), (152.9, 105.5)], ["In1.Cu", "In2.Cu"], None, "SMA_PAD_VOID")

# ---- hand drawn copper
pre_vias, segs = [], []


def track(n, layer, a, c, w):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(MM(w)); t.SetLayer(LAYER[layer])
    t.SetNet(net(n)); t.SetLocked(True)
    board.Add(t)
    segs.append((a, c, w / 2, n))


def via(n, x, y, d=VIA, drill=DRILL):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(V(x, y)); v.SetWidth(MM(d)); v.SetDrill(MM(drill))
    v.SetNet(net(n)); v.SetLocked(True)
    board.Add(v)
    pre_vias.append((x, y))


for n, layer, pts, w in D.TRACKS:
    for a, c in zip(pts, pts[1:]):
        track(n, layer, a, c, RF_WIDTH if w == "rf" else w)
for n, x, y in D.VIAS:
    via(n, x, y)
for n, x, y, cols, rows, pitch in D.VIA_ARRAYS:
    for i in range(cols):
        for j in range(rows):
            via(n, round(x + i * pitch, 3), round(y + j * pitch, 3))

# ---- a short stub and via from every GND and +3V3 pad to its inner plane
CLR = 0.2
VR = VIA / 2


def box(item):
    bb = item.GetBoundingBox()
    return TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom())


pads = [(box(p), p.GetNetname(), p.HasHole()) for f in board.GetFootprints() for p in f.Pads()]
keepouts = [(X0, Y0, D.ANTENNA_EDGE, Y1), (152.4, 100, 155.6, 109.0)]
pours = [(pts, n) for n, layers, pts, _ in D.POURS]


def in_poly(x, y, pts):
    c = False
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def seg_dist(p, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def near_pour(x, y, n, m):
    for pts, pn in pours:
        if pn != n and (in_poly(x, y, pts) or any(seg_dist((x, y), a, c) < m for a, c in zip(pts, pts[1:] + pts[:1]))):
            return True
    return False


def via_fits(x, y, n):
    if not (X0 + 0.9 < x < X1 - 0.9 and Y0 + 0.9 < y < Y1 - 0.9):
        return False
    if any(a - VR <= x <= c + VR and t - VR <= y <= d + VR for a, t, c, d in keepouts):
        return False
    for (a, t, c, d), pn, hole in pads:
        k = VR + (0.25 if hole else CLR)       # also keeps vias out of same-net pads, so solder is not drained
        if pn.lstrip("/") == n and not hole:
            k = VR + 0.05
        if a - k <= x <= c + k and t - k <= y <= d + k:
            return False
    if any(math.hypot(x - vx, y - vy) < VIA + CLR for vx, vy in pre_vias):
        return False
    if any(sn != n and seg_dist((x, y), a, c) < hw + VR + CLR for a, c, hw, sn in segs):
        return False
    return not near_pour(x, y, n, VR + 0.25)


def stub_ok(p, q, n, hw):
    for i in range(13):
        x, y = p[0] + (q[0] - p[0]) * i / 12, p[1] + (q[1] - p[1]) * i / 12
        k = hw + CLR
        for (a, t, c, d), pn, _ in pads:
            if pn.lstrip("/") != n and a - k <= x <= c + k and t - k <= y <= d + k:
                return False
        if any(sn != n and seg_dist((x, y), a, c) < shw + k for a, c, shw, sn in segs):
            return False
        if near_pour(x, y, n, hw + 0.25):
            return False
    return True


count, skipped, seen = 0, [], set()
for fp in board.GetFootprints():
    for pad in fp.Pads():
        n = pad.GetNetname().lstrip("/")
        if n not in D.RAIL_NETS or pad.HasHole():
            continue
        key = (fp.GetReference(), pad.GetNumber(), pad.GetPosition().x, pad.GetPosition().y)
        if key in seen or (fp.GetReference() == "U3" and pad.GetNumber() == "41") or fp.GetReference() in ("Q2", "Q3", "J7"):
            continue
        seen.add(key)
        x, y = TO(pad.GetPosition().x), TO(pad.GetPosition().y)
        own = box(pad)
        w = min(0.4, own[2] - own[0], own[3] - own[1])
        fx, fy = TO(fp.GetPosition().x), TO(fp.GetPosition().y)
        away = math.atan2(y - fy, x - fx)
        best = None
        for extra in (0.05, 0.2, 0.4, 0.7, 1.0, 1.4):
            for k in range(24):
                ang = away + ((k + 1) // 2) * (math.pi / 12) * (1 if k % 2 else -1)
                hx, hy = (own[2] - own[0]) / 2 + VR + extra, (own[3] - own[1]) / 2 + VR + extra
                c, s = math.cos(ang), math.sin(ang)
                r_ = min(hx / abs(c) if abs(c) > 1e-6 else 1e9, hy / abs(s) if abs(s) > 1e-6 else 1e9)
                q = (x + r_ * c, y + r_ * s)
                if via_fits(q[0], q[1], n) and stub_ok((x, y), q, n, w / 2):
                    best = (round(q[0], 3), round(q[1], 3))
                    break
            if best:
                break
        if best is None:
            skipped.append("%s.%s" % (fp.GetReference(), pad.GetNumber()))
            continue
        track(n, "F.Cu", (x, y), best, w)
        via(n, *best)
        count += 1
print("plane vias: %d pads, left for the router: %s" % (count, ", ".join(skipped) or "none"))

# ---- silkscreen: fixed labels first, then each reference goes to the nearest free spot beside its part
silk_taken = []


def overlaps(a, b, m=0.12):
    return a[0] < b[2] + m and a[2] > b[0] - m and a[1] < b[3] + m and a[3] > b[1] - m


for s, x, y, ang, h in SILK:
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetPosition(V(x, y)); t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(size(h)); t.SetTextThickness(MM(h * 0.15)); t.SetTextAngleDegrees(ang)
    board.Add(t)
    silk_taken.append(box(t))
for fp in board.GetFootprints():
    for g in fp.GraphicalItems():
        if g.GetLayer() == pcbnew.F_SilkS and not hasattr(g, "GetText"):
            silk_taken.append(box(g))
    for pad in fp.Pads():
        silk_taken.append(box(pad))
no_room = []
for fp in sorted(board.GetFootprints(), key=lambda f: f.GetArea()):
    t = fp.Reference()
    if not t.IsVisible():
        continue
    cy = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
    l, tp, r_, bt = TO(cy.GetLeft()), TO(cy.GetTop()), TO(cy.GetRight()), TO(cy.GetBottom())
    l, tp, r_, bt = max(l, X0), max(tp, Y0), min(r_, X1), min(bt, Y1)
    mx, my = (l + r_) / 2, (tp + bt) / 2
    best = None
    for h in (0.7, 0.6):
        t.SetTextSize(size(h)); t.SetTextThickness(MM(h * 0.15))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        for gap in (0.1, 0.4, 0.8, 1.3, 2.0):
            for ang in (0, 90):
                t.SetKeepUpright(False)
                t.SetTextAngleDegrees(ang)
                t.SetPosition(V(mx, my))
                b0 = box(t)
                w, hh = b0[2] - b0[0], b0[3] - b0[1]
                for dx in (0, -0.6, 0.6, -1.2, 1.2):
                    for px, py in ((mx + dx, tp - gap - hh / 2), (mx + dx, bt + gap + hh / 2),
                                   (l - gap - w / 2, my + dx), (r_ + gap + w / 2, my + dx)):
                        q = (px - w / 2, py - hh / 2, px + w / 2, py + hh / 2)
                        if q[0] < X0 + 0.4 or q[1] < Y0 + 0.4 or q[2] > X1 - 0.4 or q[3] > Y1 - 0.4:
                            continue
                        if not any(overlaps(q, o) for o in silk_taken):
                            best = (px, py)
                            break
                    if best:
                        break
                if best:
                    break
            if best:
                break
        if best:
            break
    if best is None:
        no_room.append(fp.GetReference())
        t.SetVisible(False)
        continue
    t.SetPosition(V(*best))
    silk_taken.append(box(t))
print("references with no room on the silkscreen: %s" % (", ".join(no_room) or "none"))

board.BuildConnectivity()
pcbnew.SaveBoard(OUT, board)

# SaveBoard resets the project file, so the rules go in afterwards.
PRO = os.path.join(HW, D.PROJECT + ".kicad_pro")
pro = json.load(open(PRO))
pro["board"]["design_settings"]["rules"].update({
    "min_clearance": 0.13, "min_track_width": 0.15, "min_via_diameter": 0.5, "min_via_annular_width": 0.13,
    "min_through_hole_diameter": 0.2, "min_copper_edge_clearance": 0.29, "min_hole_clearance": 0.2,
    "min_hole_to_hole": 0.25, "min_text_height": 0.5, "min_text_thickness": 0.08, "min_silk_clearance": 0.0})


def netclass(name, clr, tw, prio):
    return {"name": name, "clearance": clr, "track_width": tw, "via_diameter": VIA, "via_drill": DRILL,
            "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_width": 0.2, "diff_pair_gap": 0.2,
            "diff_pair_via_gap": 0.25, "wire_width": 6, "bus_width": 12, "line_style": 0,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": prio}


pro["net_settings"]["classes"] = [netclass("Default", 0.13, 0.2, 2147483647), netclass("Power", 0.2, 0.5, 0),
                                  netclass("Rail", 0.13, 0.3, 1), netclass("RF", 0.3, RF_WIDTH, 2)]
pat = lambda n: n if n in D.POWER_SYMBOLS else "/" + n
pro["net_settings"]["netclass_patterns"] = (
    [{"netclass": "Power", "pattern": pat(n)} for n in D.POWER_NETS]
    + [{"netclass": "Rail", "pattern": pat(n)} for n in D.RAIL_NETS]
    + [{"netclass": "RF", "pattern": pat(n)} for n in D.RF_NETS])
json.dump(pro, open(PRO, "w"), indent=2)
print("board: %d footprints" % len(board.GetFootprints()))
