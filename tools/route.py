"""Autoroute the signal nets with Freerouting, add ground stitching vias, fill the pours.

Run with the Python inside KiCad, after gen_pcb.py. pcbnew cannot safely load a board twice in one
process, so each stage runs in its own process.
"""
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew
import design as D

HW = os.path.join(HERE, "..", "hardware")
BUILD = os.path.join(HERE, "..", "build")
PCB = os.path.join(HW, D.PROJECT + ".kicad_pcb")
DSN, SES = (os.path.join(BUILD, D.PROJECT + e) for e in (".dsn", ".ses"))
JAR = os.path.join(HERE, "freerouting-1.9.0.jar")
JAVA = os.environ.get("JAVA", "java")      # needs Java 17
PASSES = sys.argv[1] if len(sys.argv) > 1 else "40"
STAGE = sys.argv[2] if len(sys.argv) > 2 else "route"
MM, TO = pcbnew.FromMM, pcbnew.ToMM
VR = 0.3


def tracks(b):
    try:
        return list(b.GetTracks())
    except TypeError:
        return []


def next_stage(name):
    sys.exit(subprocess.call([sys.executable, os.path.abspath(__file__), PASSES, name]))


OPEN_POURS = ("GND_TOP", "GND_BOT", "GND_IN2")
HATCH = 0.501      # odd width, so these helper tracks can be found and removed after routing


def hatch(board):
    """Freerouting lets signals cut through a pour. Fill the power pours with fixed tracks so it goes around.

    Only the copy handed to the router gets these. It also gets a keepout along the board edge.
    """
    boxes = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            boxes.append((TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom()), p.GetNetCode(), p.HasHole()))
    for t in tracks(board):
        bb = t.GetBoundingBox()
        boxes.append((TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom()), t.GetNetCode(), t.GetClass() == "PCB_VIA"))
    k = HATCH / 2 + 0.27
    new = []
    for z in board.Zones():
        name = z.GetZoneName()
        if z.GetIsRuleArea() or name in OPEN_POURS + ("GND_PLANE", "3V3_PLANE"):
            continue
        for layer, L in (("F.Cu", pcbnew.F_Cu), ("B.Cu", pcbnew.B_Cu)):
            if not z.IsOnLayer(L):
                continue
            pts = next(p for n, ls, p, nm in D.POURS if nm == name)
            y = min(p[1] for p in pts) + 0.3
            while y < max(p[1] for p in pts) - 0.25:
                xs = sorted(x1 + (y - y1) * (x2 - x1) / (y2 - y1) for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]) if (y1 > y) != (y2 > y))
                for a, c in zip(xs[::2], xs[1::2]):
                    x, start, last = a + 0.28, None, None
                    while x <= c - 0.28 + 1e-6:
                        ok = not any(b[4] != z.GetNetCode() and (b[5] or layer == "F.Cu") and b[0] - k < x < b[2] + k and b[1] - k < y < b[3] + k for b in boxes)
                        if ok:
                            start = x if start is None else start
                            last = x
                        if (not ok or x + 0.1 > c - 0.28) and start is not None:
                            if last - start > 0.2:
                                new.append((start, last, y, L, z.GetNet()))
                            start = None
                        x += 0.1
                y += 0.45
    for a, c, y, L, n in new:
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pcbnew.VECTOR2I(MM(a), MM(y))); t.SetEnd(pcbnew.VECTOR2I(MM(c), MM(y)))
        t.SetWidth(MM(HATCH)); t.SetLayer(L); t.SetNet(n); t.SetLocked(True)
        board.Add(t)
    b = D.BOARD
    X0, Y0, X1, Y1 = b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]
    for x0, y0, x1, y1 in ((X0, Y0, X1, Y0 + 0.35), (X0, Y1 - 0.35, X1, Y1), (X1 - 0.35, Y0, X1, Y1)):
        z = pcbnew.ZONE(board)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
        z.SetLayerSet(ls)
        z.Outline().NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            z.Outline().Append(MM(x), MM(y))
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(False)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        board.Add(z)


def route():
    board = pcbnew.LoadBoard(PCB)
    hatch(board)
    for z in list(board.Zones()):       # outer ground pours would block the router, they get filled later
        if z.GetZoneName() in OPEN_POURS:
            board.Remove(z)
    if not pcbnew.ExportSpecctraDSN(board, DSN):
        raise SystemExit("DSN export failed")
    dsn = open(DSN).read()
    dsn = re.sub(r"(\(layer In[12]\.Cu\s*\(type )signal", r"\1power", dsn)
    open(DSN, "w").write(dsn)
    if os.path.exists(SES):
        os.remove(SES)
    subprocess.call(["nice", JAVA, "-jar", JAR, "-de", DSN, "-do", SES, "-mp", PASSES, "-mt", "1", "-dct", "0"], timeout=1500)
    if not os.path.exists(SES):
        raise SystemExit("Freerouting wrote no result")
    next_stage("import")


def import_ses():
    board = pcbnew.LoadBoard(PCB)
    if not pcbnew.ImportSpecctraSES(board, SES):
        raise SystemExit("SES import failed")
    for t in tracks(board):
        if t.GetClass() == "PCB_TRACK" and (t.GetWidth() == MM(HATCH) or t.GetLength() < MM(0.02)):
            board.Delete(t)
    pcbnew.SaveBoard(PCB, board)
    next_stage("finish")


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def finish():
    board = pcbnew.LoadBoard(PCB)
    gnd = board.FindNet("GND")
    b = D.BOARD
    rects, segs, vias = [], [], []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            bb = pad.GetBoundingBox()
            k = 0.25 if pad.HasHole() or pad.GetNetCode() != gnd.GetNetCode() else 0.05
            rects.append((TO(bb.GetLeft()) - k, TO(bb.GetTop()) - k, TO(bb.GetRight()) + k, TO(bb.GetBottom()) + k))
    for z in board.Zones():
        if z.GetIsRuleArea() or (z.GetNetCode() != gnd.GetNetCode() and z.GetZoneName() != "3V3_PLANE"):
            pts = z.Outline().COutline(0)
            poly = [(TO(pts.CPoint(i).x), TO(pts.CPoint(i).y)) for i in range(pts.PointCount())]
            segs += [(a[0], a[1], c[0], c[1], 0.05) for a, c in zip(poly, poly[1:] + poly[:1])]
            rects.append(("poly", poly))
    rects.append((b["x"], b["y"], D.ANTENNA_EDGE, b["y"] + b["h"]))
    # drop router stubs that lie on top of a hand drawn track
    lines, extra = [t for t in tracks(board) if t.GetClass() == "PCB_TRACK"], []
    for t in lines:
        for o in lines:
            if o is not t and o.GetNetCode() == t.GetNetCode() and o.GetLayer() == t.GetLayer() and o.GetWidth() > t.GetWidth():
                a, c = o.GetStart(), o.GetEnd()
                if all(seg_dist(TO(p.x), TO(p.y), TO(a.x), TO(a.y), TO(c.x), TO(c.y)) < 0.01 for p in (t.GetStart(), t.GetEnd())):
                    extra.append(t)
                    break
    for t in extra:
        board.Delete(t)
    for t in tracks(board):
        if t.GetClass() == "PCB_VIA":
            vias.append((TO(t.GetPosition().x), TO(t.GetPosition().y)))
        elif t.GetNetCode() != gnd.GetNetCode():
            segs.append((TO(t.GetStart().x), TO(t.GetStart().y), TO(t.GetEnd().x), TO(t.GetEnd().y), TO(t.GetWidth()) / 2))
    # the antenna section wants a tight fence, the rest a coarse grid
    spots = [(154 + sx * dx, 105.0 + i * 0.95) for i in range(6) for sx in (-1, 1) for dx in (0.95, 1.5, 2.1)]
    y = b["y"] + 1.2
    while y < b["y"] + b["h"] - 1:
        x = b["x"] + 1.2
        while x < b["x"] + b["w"] - 1:
            spots.append((x, y))
            x += 2.4
        y += 2.4

    def inside(x, y, poly):
        c = False
        for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                c = not c
        return c

    n = 0
    for x, y in spots:
        bad = any(inside(x, y, r[1]) if r[0] == "poly" else (r[0] - VR <= x <= r[2] + VR and r[1] - VR <= y <= r[3] + VR)
                  for r in rects)
        if bad or any(math.hypot(x - a, y - c) < 0.85 for a, c in vias) or \
                any(seg_dist(x, y, *s[:4]) < s[4] + VR + 0.21 for s in segs):
            continue
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3)); v.SetNet(gnd)
        board.Add(v)
        vias.append((x, y))
        n += 1
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print("stitching vias: %d, copper items: %d" % (n, len(tracks(board))))


{"route": route, "import": import_ses, "finish": finish}[STAGE]()
