"""Dump the finished board (pads, tracks, vias, filled copper) to build/board.json for the layout checks.

Run with the Python inside KiCad. It only reads the .kicad_pcb file, never design.py.
"""
import json
import os
import sys

import pcbnew

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "hardware", "rocket_flight_computer.kicad_pcb")
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "build", "board.json")
TO = pcbnew.ToMM
b = pcbnew.LoadBoard(path)
CU = {"F.Cu": pcbnew.F_Cu, "In1.Cu": pcbnew.In1_Cu, "In2.Cu": pcbnew.In2_Cu, "B.Cu": pcbnew.B_Cu}
xy = lambda p: [round(TO(p.x), 4), round(TO(p.y), 4)]


def chain(c):
    return [xy(c.CPoint(i)) for i in range(c.PointCount())]


def poly(ps):
    return [{"outer": chain(ps.COutline(i)), "holes": [chain(ps.CHole(i, h)) for h in range(ps.HoleCount(i))]}
            for i in range(ps.OutlineCount())]


d = {"pads": [], "tracks": [], "vias": [], "zones": []}
for fp in b.GetFootprints():
    for p in fp.Pads():
        shapes = {}
        for name, l in CU.items():
            if p.IsOnLayer(l):
                ps = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(ps, l, 0, pcbnew.FromMM(0.01), pcbnew.ERROR_INSIDE)
                shapes[name] = poly(ps)
        if p.GetNumber():
            d["pads"].append({"ref": fp.GetReference(), "pin": p.GetNumber(), "net": p.GetNetname().lstrip("/"),
                              "at": xy(p.GetPosition()), "shapes": shapes, "hole": p.HasHole()})
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        d["vias"].append({"at": xy(t.GetPosition()), "net": t.GetNetname().lstrip("/"),
                          "d": TO(t.GetWidth(pcbnew.F_Cu)), "drill": TO(t.GetDrillValue())})
    else:
        d["tracks"].append({"a": xy(t.GetStart()), "b": xy(t.GetEnd()), "w": TO(t.GetWidth()),
                            "layer": b.GetLayerName(t.GetLayer()), "net": t.GetNetname().lstrip("/")})
for z in b.Zones():
    if z.GetIsRuleArea():
        continue
    for name, l in CU.items():
        if z.IsOnLayer(l):
            d["zones"].append({"name": z.GetZoneName(), "net": z.GetNetname().lstrip("/"), "layer": name,
                               "polys": poly(z.GetFilledPolysList(l))})
json.dump(d, open(out, "w"))
print("exported %d pads, %d tracks, %d vias" % (len(d["pads"]), len(d["tracks"]), len(d["vias"])))
