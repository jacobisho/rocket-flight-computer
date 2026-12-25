"""Write hardware/rocket_flight_computer.kicad_sch from design.py.

Pins joined by a line in design.WIRES get a drawn wire. Every other pin gets a short stub
ending in a net label or a power symbol.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design as D
from ids import uid
from sexp import Sym, dump, find, find1, parse

SYMLIB = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/"
HW = os.path.join(HERE, "..", "hardware")
OUT = os.path.join(HW, D.PROJECT + ".kicad_sch")
ROOT = uid("root")
STUB = 2.54
S = Sym


def r4(v):
    v = round(v, 4)
    return 0.0 if v == 0 else v


_libs = {}


def lib(name):
    if name not in _libs:
        base = HW + "/" if name == D.PROJECT else SYMLIB
        _libs[name] = {s[1]: s for s in find(parse(open(base + name + ".kicad_sym").read()), "symbol")}
    return _libs[name]


def flatten(lib_id):
    libname, name = lib_id.split(":")
    s = lib(libname)[name]
    ext = find1(s, "extends")
    if not ext:
        out = list(s)
        out[1] = lib_id
        return out
    parent = flatten(libname + ":" + ext[1])
    out = [S("symbol"), lib_id]
    over = {p[1]: p for p in find(s, "property")}
    for item in parent[2:]:
        if isinstance(item, list) and item[0] == "property" and item[1] in over:
            out.append(over.pop(item[1]))
        elif isinstance(item, list) and item[0] == "symbol":
            sub = list(item)
            sub[1] = sub[1].replace(ext[1] + "_", name + "_", 1)
            out.append(sub)
        else:
            out.append(item)
    out.extend(over.values())
    return out


def rotate(x, y, rot):
    """Rotate counter clockwise in library axes (y up)."""
    return {0: (x, y), 90: (-y, x), 180: (-x, -y), 270: (y, -x)}[rot]


def pins_of(sym):
    res = []
    for sub in find(sym, "symbol"):
        unit, style = (int(v) for v in sub[1].rsplit("_", 2)[1:])
        if unit in (0, 1) and style in (0, 1):
            for p in find(sub, "pin"):
                at = find1(p, "at")
                res.append((find1(p, "number")[1], float(at[1]), float(at[2]), int(float(at[3]))))
    return res


OUTWARD = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}   # screen axes, y down
items, wires, lib_symbols = [], [], {}
pin_at, pin_dir = {}, {}
npwr = [0]


def effects(size=1.27, just=None, bold=False):
    e = [S("effects"), [S("font"), [S("size"), size, size]] + ([[S("bold"), S("yes")]] if bold else [])]
    if just:
        e.append([S("justify")] + [S(j) for j in just.split()])
    return e


def prop(name, value, x, y, ang=0, hide=False, just=None):
    return ([S("property"), name, value, [S("at"), r4(x), r4(y), ang]]
            + ([[S("hide"), S("yes")]] if hide else []) + [effects(just=just)])


def body(sym):
    """Drawn outline without pins, screen axes at rotation 0."""
    xs, ys = [], []
    for sub in find(sym, "symbol"):
        for g in find(sub, "rectangle"):
            for k in ("start", "end"):
                xs.append(float(find1(g, k)[1]))
                ys.append(-float(find1(g, k)[2]))
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def field_layout(p, sym):
    """Where to print the reference and value so they stay off the wires."""
    x, y, rot = p["sch"]
    kind = p["sym"].split(":")[1]
    flip = 90 if rot in (90, 270) else 0
    vertical_two_pin = (kind in ("R", "C", "C_Polarized") and rot in (0, 180)) or \
                       (kind in ("LED", "D_Zener") and rot in (90, 270))
    if vertical_two_pin and rot == 90:
        return (x + 2.54, y - 1.27, 90, "right"), (x + 2.54, y + 1.27, 90, "right")
    if vertical_two_pin:
        return (x + 2.54, y - 1.27, flip, "left"), (x + 2.54, y + 1.27, flip, "left")
    if p["ref"] == "C4":
        return (x, y + 3.302, flip, None), (x, y + 5.588, flip, None)
    if p["ref"] in ("U3", "U7", "U8"):
        return (x + 2.54, y + body(sym)[1] - 3.556, 0, "left"), (x + 2.54, y + body(sym)[1] - 1.27, 0, "left")
    if p["ref"] == "U2":
        return (x + 6.35, y - 6.35, 0, "left"), (x + 6.35, y - 4.064, 0, "left")
    if kind in ("R", "C", "L"):
        return (x, y - 2.794, flip, None), (x, y + 2.794, flip, None)
    if kind == "D_Schottky":
        return (x, y - 5.08, 0, None), (x, y - 2.794, 0, None)
    if kind == "DMP3013SFV":
        return (x, y - 7.62, flip, None), (x, y - 5.334, flip, None)
    if kind in ("CSD16327Q3", "AO3400A"):
        return (x + 5.08, y - 1.27, 0, "left"), (x + 5.08, y + 1.27, 0, "left")
    if kind == "Conn_01x02":
        return (x, y - 7.62 if rot == 180 else y - 5.08, 0, None), (x, y - 5.334 if rot == 180 else y - 2.794, 0, None)
    if kind == "SW_Push":
        return (x, y - 6.35, 0, None), (x, y - 4.064, 0, None)
    if kind == "Buzzer":
        return (x + 5.08, y - 1.27, 0, "left"), (x + 5.08, y + 1.27, 0, "left")
    if kind == "Conn_Coaxial":
        return (x + 5.08, y - 1.27, 0, "left"), (x + 5.08, y + 1.27, 0, "left")
    if kind == "TestPoint":
        return (x + 1.905, y - 3.81, 0, "left"), (x + 1.905, y - 1.27, 0, "left")
    if kind == "MountingHole":
        return (x + 3.81, y - 1.27, 0, "left"), (x + 3.81, y + 1.27, 0, "left")
    if kind == "Conn_01x05_MountingPin":
        return (x + 3.81, y - 1.27, 0, "left"), (x + 3.81, y + 1.27, 0, "left")
    b = body(sym)
    if b:
        return (x + b[0], y + b[1] - 3.556, 0, "left"), (x + b[0], y + b[1] - 1.27, 0, "left")
    return (x + 2.54, y - 2.54, 0, "left"), (x + 2.54, y, 0, "left")


def place(lib_id, ref, value, x, y, rot, fields=None, footprint="", extra=None, in_bom=True, dnp=False):
    sym = lib_symbols.setdefault(lib_id, flatten(lib_id))
    node = [S("symbol"), [S("lib_id"), lib_id], [S("at"), r4(x), r4(y), rot], [S("unit"), 1],
            [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes" if in_bom else "no")],
            [S("on_board"), S("yes")], [S("dnp"), S("yes" if dnp else "no")], [S("uuid"), uid("sym", ref)]]
    hide_ref = ref.startswith("#")
    fr, fv = fields or ((x, y, 0, None), (x, y, 0, None))
    node.append(prop("Reference", ref, *fr[:3], hide=hide_ref, just=fr[3]))
    node.append(prop("Value", value, *fv[:3], hide=ref.startswith("#FLG"), just=fv[3]))
    for name in ("Footprint", "Datasheet", "Description"):
        src = [p for p in find(sym, "property") if p[1] == name]
        node.append(prop(name, footprint if name == "Footprint" else (src[0][2] if src else ""), x, y, 0, True))
    for k, v in (extra or {}).items():
        node.append(prop(k, v, x, y, 0, True))
    for num in sorted(set(q[0] for q in pins_of(sym))):
        node.append([S("pin"), num, [S("uuid"), uid("pin", ref, num)]])
    node.append([S("instances"), [S("project"), D.PROJECT, [S("path"), "/" + ROOT, [S("reference"), ref], [S("unit"), 1]]]])
    items.append(node)


def wire(x1, y1, x2, y2):
    a, b = (r4(x1), r4(y1)), (r4(x2), r4(y2))
    if a != b and (a, b) not in wires and (b, a) not in wires:
        wires.append((a, b))


def label(net, x, y, d):
    ang, just = {(-1, 0): (180, "right"), (1, 0): (0, "left"), (0, -1): (90, "left"), (0, 1): (270, "right")}[d]
    items.append([S("label"), net, [S("at"), r4(x), r4(y), ang], effects(just=just + " bottom"),
                  [S("uuid"), uid("label", net, x, y)]])


def power(net, x, y, d):
    npwr[0] += 1
    down = net == "GND"
    rot = ({(0, 1): 0, (0, -1): 180, (-1, 0): 270, (1, 0): 90} if down else
           {(0, -1): 0, (0, 1): 180, (-1, 0): 90, (1, 0): 270})[d]
    dist = 3.81 if down or d[1] else 5.08
    tx, ty = x + d[0] * dist, y + d[1] * dist
    ang = 90 if rot in (90, 270) else 0
    just = {(-1, 0): "right", (1, 0): "left"}.get(d)
    if rot == 90:      # KiCad mirrors the justification of text turned with its symbol
        just = {"left": "right", "right": "left"}[just]
    if d[0]:
        tx = x + d[0] * 3.302
    place(D.POWER_SYMBOLS[net], "#PWR%03d" % npwr[0], net, x, y, rot, ((x, y, 0, None), (tx, ty, ang, just)), in_bom=False)


def net_end(net, x, y, d):
    (power if net in D.POWER_SYMBOLS else label)(net, x, y, d)


def text(s, x, y, size, bold=False):
    items.append([S("text"), s, [S("exclude_from_sim"), S("no")], [S("at"), x, y, 0], effects(size, "left top", bold),
                  [S("uuid"), uid("text", s[:40], x, y)]])


# ---- parts
nets_of_pin = {}
for p in D.PARTS:
    x, y, rot = p["sch"]
    sym = flatten(p["sym"])
    extra = {k: p[q] for k, q in (("MPN", "mpn"), ("Notes", "note")) if p.get(q)}
    place(p["sym"], p["ref"], p["value"], x, y, rot, field_layout(p, sym), p["fp"], extra,
          p.get("in_bom", True), p.get("dnp", False))
    for num, px, py, prot in pins_of(sym):
        if num not in p["pins"]:
            raise SystemExit("%s pin %s is missing from design.py" % (p["ref"], num))
        rx, ry = rotate(px, py, rot)
        key = (p["ref"], num)
        pin_at[key] = (r4(x + rx), r4(y - ry))
        pin_dir[key] = OUTWARD[(prot + rot) % 360]
        nets_of_pin[key] = p["pins"][num]

# ---- drawn wires
touched = set()
for path in D.WIRES:
    pts = []
    for e in path:
        if isinstance(e, str):
            ref, num = e.split(".")
            touched.add(pin_at[(ref, num)])
            pts.append(pin_at[(ref, num)])
        else:
            pts.append((r4(e[0]), r4(e[1])))
    for a, b in zip(pts, pts[1:]):
        if a[0] != b[0] and a[1] != b[1]:
            wire(a[0], a[1], b[0], a[1])
            wire(b[0], a[1], b[0], b[1])
        else:
            wire(a[0], a[1], b[0], b[1])


def on_wire(pt, w):
    (x1, y1), (x2, y2) = w
    return (min(x1, x2) <= pt[0] <= max(x1, x2) and min(y1, y2) <= pt[1] <= max(y1, y2)
            and (pt[0] == x1 == x2 or pt[1] == y1 == y2))


# ---- stubs for the rest
done = {}
for key, pt in pin_at.items():
    net = nets_of_pin[key]
    if pt in done:
        if done[pt] != net and pt not in touched:
            raise SystemExit("%s: pins at one point have different nets" % (key,))
        continue
    done[pt] = net
    if any(on_wire(pt, w) for w in wires) or pt in touched:
        continue
    d = pin_dir[key]
    if net is None:
        items.append([S("no_connect"), [S("at"), *pt], [S("uuid"), uid("nc", *pt)]])
        continue
    two_pin = key[0][0] in "RCDL" or key[0].startswith("TP")
    if two_pin and net in D.POWER_SYMBOLS:
        net_end(net, *pt, d)
        continue
    end = (r4(pt[0] + d[0] * STUB), r4(pt[1] + d[1] * STUB))
    wire(*pt, *end)
    net_end(net, *end, (1, 0) if d[1] and net not in D.POWER_SYMBOLS else d)

for net, x, y, how in D.LABELS:
    if how in ("tag", "tagdown"):
        items.append([S("label"), net, [S("at"), r4(x), r4(y), 0], effects(just="left bottom" if how == "tag" else "left top"),
                      [S("uuid"), uid("label", net, x, y)]])
    else:
        net_end(net, x, y, {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}[how])

# ---- power flags
for i, net in enumerate(D.PWR_FLAG_NETS):
    x, y = 20.32 + i * 17.78, 238.76
    place("power:PWR_FLAG", "#FLG%02d" % (i + 1), "PWR_FLAG", x, y, 0, in_bom=False)
    wire(x, y, x + 7.62, y)
    net_end(net, x + 7.62, y, (1, 0))

# ---- wires and junction dots
pins_here = {}
for pt in pin_at.values():
    pins_here[pt] = 1
for a, b in wires:
    items.append([S("wire"), [S("pts"), [S("xy"), *a], [S("xy"), *b]], [S("stroke"), [S("width"), 0], [S("type"), S("default")]],
                  [S("uuid"), uid("wire", *a, *b)]])
for pt in sorted(set(q for w in wires for q in w) | set(pins_here)):
    arms = pins_here.get(pt, 0)
    for w in wires:
        if on_wire(pt, w):
            arms += 1 if pt in w else 2
    if arms >= 3:
        items.append([S("junction"), [S("at"), *pt], [S("diameter"), 0], [S("color"), 0, 0, 0, 0], [S("uuid"), uid("j", *pt)]])

for title, x1, y1, x2, y2 in D.BLOCKS:
    items.append([S("rectangle"), [S("start"), x1, y1], [S("end"), x2, y2],
                  [S("stroke"), [S("width"), 0.15], [S("type"), S("dash")]], [S("fill"), [S("type"), S("none")]],
                  [S("uuid"), uid("rect", x1, y1)]])
    text(title, x1 + 1.5, y1 + 1.5, 2.0, True)
for x, y, s, bold in D.NOTES:
    text(s, x, y, 2.0 if bold else 1.5, bold)

sch = [S("kicad_sch"), [S("version"), 20250114], [S("generator"), "eeschema"], [S("generator_version"), "9.0"],
       [S("uuid"), ROOT], [S("paper"), "A3"],
       [S("title_block"), [S("title"), "Rocket flight computer"], [S("date"), "2026-12-24"], [S("rev"), "A"],
        [S("company"), "Jacob Isho"], [S("comment"), 1, "Designed and simulated. Not manufactured."]],
       [S("lib_symbols")] + list(lib_symbols.values())] + items + [
       [S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]], [S("embedded_fonts"), S("no")]]
with open(OUT, "w") as f:
    f.write(dump(sch) + "\n")
print("schematic: %d parts, %d wires" % (len(D.PARTS), len(wires)))
