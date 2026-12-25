"""Write the three sensor symbols and the BMP390 footprint that KiCad 10 does not ship.

Pin names and numbers come from the manufacturer pin tables (see README for which were checked).
"""
import os
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.join(HERE, "..", "hardware")
NAME = "rocket_flight_computer"

# name: (footprint, description, left pins, right pins); each pin is (number, name, type)
SYMBOLS = {
    "ICM-42688-P": (
        "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y",
        "6-axis IMU, 16 g and 2000 deg/s, SPI/I2C",
        [("12", "~{CS}", "input"), ("13", "SCLK", "input"), ("14", "SDI", "bidirectional"),
         ("1", "SDO", "tri_state"), ("4", "INT1", "output"), ("9", "INT2/CLKIN", "bidirectional")],
        [("8", "VDD", "power_in"), ("5", "VDDIO", "power_in"), ("2", "RESV", "passive"),
         ("3", "RESV", "passive"), ("7", "RESV", "passive"), ("10", "RESV", "passive"),
         ("11", "RESV", "passive"), ("6", "GND", "power_in")]),
    "BMP390": (
        NAME + ":Bosch_LGA-10_2x2mm_P0.5mm",
        "Barometric pressure sensor, 300 to 1250 hPa, SPI/I2C",
        [("6", "~{CSB}", "input"), ("2", "SCK", "input"), ("4", "SDI", "bidirectional"),
         ("5", "SDO", "tri_state"), ("7", "INT", "output")],
        [("10", "VDD", "power_in"), ("1", "VDDIO", "power_in"), ("3", "VSS", "power_in"),
         ("8", "VSS", "power_in"), ("9", "VSS", "power_in")]),
    "ADXL375": (
        "Package_LGA:LGA-14_3x5mm_P0.8mm_LayoutBorder1x6y",
        "3-axis 200 g accelerometer, SPI/I2C",
        [("7", "~{CS}", "input"), ("14", "SCLK", "input"), ("13", "SDI", "bidirectional"),
         ("12", "SDO", "tri_state"), ("8", "INT1", "output"), ("9", "INT2", "output"),
         ("10", "NC", "passive")],
        [("6", "VS", "power_in"), ("1", "VDD_I/O", "power_in"), ("3", "RES_VS", "passive"),
         ("2", "GND", "power_in"), ("4", "GND", "power_in"), ("5", "GND", "power_in"),
         ("11", "RES_GND", "passive")]),
}


def symbol(name, fp, desc, left, right):
    n = max(len(left), len(right))
    top = round((n - 1) / 2) * 2.54
    w = 11.43
    ybot = top - (n - 1) * 2.54 - 2.54
    font = "(effects (font (size 1.27 1.27))%s)"
    out = ['\t(symbol "%s"' % name, "\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)",
           '\t\t(property "Reference" "U" (at %.2f %.2f 0) %s)' % (-w, top + 3.81, font % " (justify left)"),
           '\t\t(property "Value" "%s" (at %.2f %.2f 0) %s)' % (name, -w, ybot - 1.27, font % " (justify left)"),
           '\t\t(property "Footprint" "%s" (at 0 0 0) (hide yes) %s)' % (fp, font % ""),
           '\t\t(property "Datasheet" "" (at 0 0 0) (hide yes) %s)' % (font % ""),
           '\t\t(property "Description" "%s" (at 0 0 0) (hide yes) %s)' % (desc, font % ""),
           '\t\t(symbol "%s_0_1" (rectangle (start %.2f %.2f) (end %.2f %.2f) '
           "(stroke (width 0.254) (type default)) (fill (type background))))" % (name, -w, top + 2.54, w, ybot),
           '\t\t(symbol "%s_1_1"' % name]
    for pins, x, rot in ((left, -w - 2.54, 0), (right, w + 2.54, 180)):
        for i, (num, pname, typ) in enumerate(pins):
            out.append('\t\t\t(pin %s line (at %.2f %.2f %d) (length 2.54) (name "%s" %s) (number "%s" %s))'
                       % (typ, x, top - i * 2.54, rot, pname, font % "", num, font % ""))
    out += ["\t\t)", "\t)"]
    return "\n".join(out)


def bmp390_footprint():
    """Pads equal to the package pads, as Bosch asks for (BMP390 datasheet rev 1.7, figure 26, section 7.2)."""
    pads = [("1", 0.25, -0.7625), ("2", -0.25, -0.7625), ("3", -0.7625, -0.5), ("4", -0.7625, 0.0),
            ("5", -0.7625, 0.5), ("6", -0.25, 0.7625), ("7", 0.25, 0.7625), ("8", 0.7625, 0.5),
            ("9", 0.7625, 0.0), ("10", 0.7625, -0.5)]
    uid = lambda k: str(uuid.uuid5(uuid.NAMESPACE_DNS, NAME + k))
    fx = "(effects (font (size %s %s) (thickness %s)))"
    o = ['(footprint "Bosch_LGA-10_2x2mm_P0.5mm"', "\t(version 20241229)", '\t(generator "pcbnew")',
         '\t(layer "F.Cu")', '\t(descr "Bosch BMP390, LGA-10 2.0x2.0x0.75 mm")', '\t(tags "LGA Bosch barometer")',
         '\t(property "Reference" "REF**" (at 0 -2 0) (layer "F.SilkS") %s)' % (fx % (1, 1, 0.15)),
         '\t(property "Value" "Bosch_LGA-10_2x2mm_P0.5mm" (at 0 2 0) (layer "F.Fab") %s)' % (fx % (1, 1, 0.15)),
         "\t(attr smd)"]
    for i, (x1, y1, x2, y2, layer, wd) in enumerate([
            (-1.25, -1.25, 1.25, 1.25, "F.CrtYd", 0.05), (-1, -1, 1, 1, "F.Fab", 0.1)]):
        o.append('\t(fp_rect (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (fill no) (layer "%s") (uuid "%s"))'
                 % (x1, y1, x2, y2, wd, layer, uid("r%d" % i)))
    lines = [(-1.12, 0.8, -1.12, 1.12), (-1.12, 1.12, -0.6, 1.12), (0.6, 1.12, 1.12, 1.12), (1.12, 1.12, 1.12, 0.8),
             (-1.12, -0.8, -1.12, -1.12), (-1.12, -1.12, -0.6, -1.12)]
    for i, (x1, y1, x2, y2) in enumerate(lines):
        o.append('\t(fp_line (start %s %s) (end %s %s) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (uuid "%s"))'
                 % (x1, y1, x2, y2, uid("l%d" % i)))
    o.append('\t(fp_circle (center 0.75 -1.35) (end 0.85 -1.35) (stroke (width 0.12) (type solid)) (fill yes) '
             '(layer "F.SilkS") (uuid "%s"))' % uid("dot"))
    for num, x, y in pads:
        sx, sy = (0.275, 0.25) if abs(x) > 0.5 else (0.25, 0.275)
        o.append('\t(pad "%s" smd rect (at %s %s) (size %s %s) (layers "F.Cu" "F.Paste" "F.Mask") (uuid "%s"))'
                 % (num, x, y, sx, sy, uid("p" + num)))
    o.append(")")
    return "\n".join(o) + "\n"


def main():
    os.makedirs(os.path.join(HW, NAME + ".pretty"), exist_ok=True)
    with open(os.path.join(HW, NAME + ".kicad_sym"), "w") as f:
        f.write('(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "kicad_symbol_editor")\n')
        for name, (fp, desc, left, right) in SYMBOLS.items():
            f.write(symbol(name, fp, desc, left, right) + "\n")
        f.write(")\n")
    with open(os.path.join(HW, NAME + ".pretty", "Bosch_LGA-10_2x2mm_P0.5mm.kicad_mod"), "w") as f:
        f.write(bmp390_footprint())
    with open(os.path.join(HW, "sym-lib-table"), "w") as f:
        f.write('(sym_lib_table\n  (version 7)\n  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.kicad_sym")'
                '(options "")(descr ""))\n)\n' % (NAME, NAME))
    with open(os.path.join(HW, "fp-lib-table"), "w") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.pretty")'
                '(options "")(descr ""))\n)\n' % (NAME, NAME))


if __name__ == "__main__":
    main()
