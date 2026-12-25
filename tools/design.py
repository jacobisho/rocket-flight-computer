"""Every part, net, schematic position and board position.

gen_sch.py and gen_pcb.py both read this file, so the schematic and board use the same netlist.
Needs to run on Python 3.9 (the version inside KiCad).
Units are mm. sch=(x, y, rotation), pcb=(x, y, rotation).
"""
NC = None
PROJECT = "rocket_flight_computer"

POWER_SYMBOLS = {"GND": "power:GND", "+3V3": "power:+3V3", "VBUS": "power:VBUS",
                 "VBAT": "power:+BATT", "VSYS": "power:VCC"}
PWR_FLAG_NETS = ["GND", "+3V3", "VSYS", "VBUS", "VBAT"]

BOARD = dict(x=100.0, y=100.0, w=100.0, h=50.0, r=2.0, thickness=1.6)

R0402 = "Resistor_SMD:R_0402_1005Metric"
R0603 = "Resistor_SMD:R_0603_1608Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
LED0603 = "LED_SMD:LED_0603_1608Metric"
SMA = "Diode_SMD:D_SMA"

PARTS = []


def P(ref, sym, value, fp, pins, sch, pcb, **kw):
    PARTS.append(dict(ref=ref, sym=sym, value=value, fp=fp, pins=pins, sch=sch, pcb=pcb, **kw))


def R(ref, val, a, b, sch, pcb, fp=R0402, **kw):
    P(ref, "Device:R", val, fp, {"1": a, "2": b}, sch, pcb, **kw)


def C(ref, val, a, b, sch, pcb, fp=C0402, **kw):
    P(ref, "Device:C", val, fp, {"1": a, "2": b}, sch, pcb, **kw)


# ---- battery input
P("J1", "Connector_Generic:Conn_01x02", "XT30 2S LiPo", "Connector_AMASS:AMASS_XT30PW-M_1x02_P2.50mm_Horizontal",
  {"1": "GND", "2": "BAT_IN"}, (25.4, 40.64, 180), (178, 113.5, 0), mpn="AMASS XT30PW-M",
  note="Pad 2 is plus, as printed by the footprint silkscreen")
P("Q1", "Transistor_FET:DMP3013SFV", "DMP3013SFV", "Package_SON:Diodes_PowerDI3333-8",
  {"1": "VBAT", "2": "VBAT", "3": "VBAT", "4": "Q1_G", "5": "BAT_IN"}, (50.8, 40.64, 90), (173, 118.6, 90),
  mpn="DMP3013SFV-7")
R("R1", "10k", "Q1_G", "GND", (50.8, 49.53, 0), (173.97, 121.9, 270))
P("D1", "Device:D_Zener", "SMAJ10A", SMA, {"1": "VBAT", "2": "GND"}, (63.5, 41.91, 270), (178.6, 124.6, 0),
  mpn="SMAJ10A", note="TVS, clamps spikes when the battery is plugged in")
R("R2", "100k", "VBAT", "VBAT_SENSE", (76.2, 41.91, 0), (177.2, 128.6, 270))
R("R3", "33k", "VBAT_SENSE", "GND", (76.2, 49.53, 0), (178.4, 128.6, 90))
C("C1", "100n", "VBAT_SENSE", "GND", (88.9, 49.53, 0), (111.3, 136.8, 270))
P("D2", "Device:D_Schottky", "SS34", SMA, {"1": "VSYS", "2": "VBAT"}, (105.41, 38.1, 180), (170, 125, 0), mpn="SS34")
P("D3", "Device:D_Schottky", "SS34", SMA, {"1": "VSYS", "2": "VBUS"}, (105.41, 27.94, 180), (170, 129.2, 0), mpn="SS34")
P("C2", "Device:C_Polarized", "100u", "Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D",
  {"1": "VSYS", "2": "GND"}, (119.38, 41.91, 0), (163.5, 122.5, 90),
  note="16 V polymer tantalum. Keeps the buck fed through short battery dropouts")

# ---- 3.3 V buck
P("U1", "Regulator_Switching:AP63203WU", "AP63203WU", "Package_TO_SOT_SMD:TSOT-23-6",
  {"1": "+3V3", "2": "VSYS", "3": "VSYS", "4": "GND", "5": "SW", "6": "BST"}, (157.48, 43.18, 0), (163, 133, 180),
  mpn="AP63203WU-7")
C("C3", "10u", "VSYS", "GND", (137.16, 44.45, 0), (163, 129.9, 180), fp=C0805, note="25 V, X7R")
C("C4", "100n", "BST", "SW", (172.72, 43.18, 90), (160.9, 135.8, 180))
P("L1", "Device:L", "3.9u", "Inductor_SMD:L_Coilcraft_XAL4030-XXX", {"1": "SW", "2": "+3V3"},
  (184.15, 40.64, 90), (157, 133, 180), note="4x4 mm shielded, 3 A or more saturation")
C("C5", "22u", "+3V3", "GND", (195.58, 44.45, 0), (152.6, 131.2, 180), fp=C0805)
C("C6", "22u", "+3V3", "GND", (205.74, 44.45, 0), (152.6, 134.5, 180), fp=C0805)

# ---- arming switch
TB = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-2-3.5-H_1x02_P3.50mm_Horizontal"
P("J2", "Connector_Generic:Conn_01x02", "ARM SWITCH", TB, {"1": "PYRO_V", "2": "VBAT"},
  (238.76, 27.94, 0), (194.7, 113.4, 90), mpn="Phoenix PT 1,5/2-3,5-H")
R("R4", "100k", "PYRO_V", "ARM_SENSE", (261.62, 31.75, 0), (191.0, 129.4, 270))
R("R5", "33k", "ARM_SENSE", "GND", (261.62, 39.37, 0), (192.3, 129.4, 90))
C("C7", "100n", "ARM_SENSE", "GND", (274.32, 39.37, 0), (112.57, 136.8, 270))
R("R6", "2.2k", "PYRO_V", "ARM_LED_A", (302.26, 31.75, 0), (184.4, 144.6, 180), fp=R0603)
P("D4", "Device:LED", "RED (armed)", LED0603, {"1": "GND", "2": "ARM_LED_A"}, (302.26, 39.37, 90), (188, 144.6, 180))


# ---- deployment channels
def channel(name, jref, qref, r, cref, cg, X, dy, capx):
    n = name.upper()
    P(jref, "Connector_Generic:Conn_01x02", n + " IGNITER", TB, {"1": n + "_N", "2": "PYRO_V"},
      (X + 7.62, 60.96, 180), (194.7, 125 + dy, 90), mpn="Phoenix PT 1,5/2-3,5-H")
    R("R%d" % r, "100", "FIRE_" + n, n + "_G", (X + 13.97, 71.12, 90), (182.6, 127.7 + dy, 0))
    R("R%d" % (r + 1), "4.7k", n + "_G", "GND", (X + 20.32, 74.93, 0), (184.5, 128.21 + dy, 270))
    C(cg, "10n", n + "_G", "GND", (X + 5.08, 81.28, 0), (185.6, 128.21 + dy, 270),
      note="Soaks up the charge that couples in from the drain when the arming switch closes")
    P(qref, "Transistor_FET:CSD16327Q3", "CSD16327Q3", "Package_SON:VSON-8_3.3x3.3mm_P0.65mm_NexFET",
      {"1": "GND", "2": "GND", "3": "GND", "4": n + "_G", "5": n + "_N"}, (X + 35.56, 71.12, 0),
      (186, 125 + dy, 0), mpn="CSD16327Q3")
    R("R%d" % (r + 2), "100k", n + "_N", "CONT_" + n, (X + 55.88, 64.77, 0), (187.2, 128.2 + dy, 270))
    R("R%d" % (r + 3), "33k", "CONT_" + n, "GND", (X + 55.88, 72.39, 0), (188.5, 128.2 + dy, 90))
    C(cref, "100n", "CONT_" + n, "GND", (X + 66.04, 72.39, 0), (capx, 136.8, 270))


CHANNEL_X = (226.06, 320.04)
channel("Drogue", "J3", "Q2", 7, "C11", "C27", CHANNEL_X[0], 0, 113.84)
channel("Main", "J4", "Q3", 11, "C12", "C28", CHANNEL_X[1], 12, 115.11)

# ---- USB-C
P("J5", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
  {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "SH": "GND",
   "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS", "A5": "CC1", "B5": "CC2",
   "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN", "A8": NC, "B8": NC},
  (30.48, 96.52, 0), (131, 146.35, 0), mpn="HRO TYPE-C-31-M-12")
R("R15", "5.1k", "CC1", "GND", (81.28, 90.17, 0), (127.2, 139.4, 90))
R("R16", "5.1k", "CC2", "GND", (71.12, 92.71, 0), (134.6, 139.4, 90))
P("U2", "Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6",
  {"1": "USB_DN", "6": "USB_DN", "3": "USB_DP", "4": "USB_DP", "2": "GND", "5": "VBUS"},
  (78.74, 110.49, 0), (130.5, 138, 90), mpn="USBLC6-2SC6")
C("C13", "1u", "VBUS", "GND", (101.6, 90.17, 0), (136.6, 139.4, 90), fp=C0603)

# ---- MCU
P("U3", "RF_Module:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1-N8", "RF_Module:ESP32-S3-WROOM-1",
  {"1": "GND", "40": "GND", "41": "GND", "2": "+3V3", "3": "EN",
   "4": "VBAT_SENSE", "5": "ARM_SENSE", "6": "CONT_DROGUE", "7": "CONT_MAIN",
   "8": "BUZZER", "9": "GPS_PPS", "10": "GPS_TX", "11": "GPS_RX", "12": "LED",
   "13": "USB_DN", "14": "USB_DP", "15": NC, "16": NC, "17": "LORA_RST", "18": "FLASH_CS",
   "19": "MEM_MOSI", "20": "MEM_SCK", "21": "MEM_MISO", "22": "LORA_CS", "23": "FIRE_DROGUE",
   "24": "SENS_SCK", "25": "LORA_DIO0", "26": NC, "27": "BOOT", "28": NC, "29": NC, "30": NC,
   "31": "FIRE_MAIN", "32": "SENS_MOSI", "33": "SENS_MISO", "34": "IMU_CS", "35": "BARO_CS",
   "36": "UART_RX", "37": "UART_TX", "38": "HIGHG_CS", "39": "IMU_INT"},
  (165.1, 111.76, 0), (112.75, 125, 90), mpn="ESP32-S3-WROOM-1-N8")
C("C8", "100n", "+3V3", "GND", (196.85, 80.01, 0), (108.76, 136.8, 270))
C("C9", "22u", "+3V3", "GND", (207.01, 80.01, 0), (107.7, 139.9, 270), fp=C0805)
R("R17", "10k", "+3V3", "EN", (124.46, 148.59, 0), (111.4, 139.6, 90))
C("C10", "1u", "EN", "GND", (134.62, 156.21, 0), (110.03, 136.8, 270))
P("SW1", "Switch:SW_Push", "RESET", "Button_Switch_SMD:SW_SPST_B3U-1000P", {"1": "EN", "2": "GND"},
  (147.32, 152.4, 0), (140.3, 136.6, 0), mpn="Omron B3U-1000P")
R("R18", "10k", "+3V3", "BOOT", (177.8, 148.59, 0), (126.4, 113.6, 0))
P("SW2", "Switch:SW_Push", "BOOT", "Button_Switch_SMD:SW_SPST_B3U-1000P", {"1": "BOOT", "2": "GND"},
  (190.5, 152.4, 0), (146.0, 136.6, 0), mpn="Omron B3U-1000P")

# ---- sensors
P("U4", PROJECT + ":ICM-42688-P", "ICM-42688-P", "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y",
  {"1": "SENS_MISO", "2": NC, "3": NC, "4": "IMU_INT", "5": "+3V3", "6": "GND", "7": NC, "8": "+3V3",
   "9": NC, "10": NC, "11": NC, "12": "IMU_CS", "13": "SENS_SCK", "14": "SENS_MOSI"},
  (251.46, 118.11, 0), (126.5, 105.5, 0), mpn="ICM-42688-P")
C("C14", "100n", "+3V3", "GND", (236.22, 142.24, 0), (126.0, 108.3, 270))
C("C15", "100n", "+3V3", "GND", (248.92, 142.24, 0), (129.4, 106.5, 0))
C("C16", "2.2u", "+3V3", "GND", (261.62, 142.24, 0), (129.8, 108.3, 0), fp=C0603)
P("U5", PROJECT + ":BMP390", "BMP390", PROJECT + ":Bosch_LGA-10_2x2mm_P0.5mm",
  {"1": "+3V3", "2": "SENS_SCK", "3": "GND", "4": "SENS_MOSI", "5": "SENS_MISO", "6": "BARO_CS", "7": NC,
   "8": "GND", "9": "GND", "10": "+3V3"}, (314.96, 118.11, 0), (135.5, 105.5, 0), mpn="BMP390")
C("C17", "100n", "+3V3", "GND", (307.34, 142.24, 0), (138.0, 105.0, 0))
C("C18", "100n", "+3V3", "GND", (320.04, 142.24, 0), (136.6, 102.9, 0))
P("U6", PROJECT + ":ADXL375", "ADXL375", "Package_LGA:LGA-14_3x5mm_P0.8mm_LayoutBorder1x6y",
  {"1": "+3V3", "2": "GND", "3": NC, "4": "GND", "5": "GND", "6": "+3V3", "7": "HIGHG_CS", "8": NC, "9": NC,
   "10": NC, "11": "GND", "12": "SENS_MISO", "13": "SENS_MOSI", "14": "SENS_SCK"},
  (378.46, 118.11, 0), (117.3, 105.5, 0), mpn="ADXL375BCCZ")
C("C19", "100n", "+3V3", "GND", (365.76, 142.24, 0), (114.6, 103.9, 270))
C("C20", "100n", "+3V3", "GND", (378.46, 142.24, 0), (114.95, 107.6, 270))
C("C21", "10u", "+3V3", "GND", (391.16, 142.24, 0), (117.3, 109.5, 0), fp=C0603)
R("R19", "10k", "+3V3", "IMU_CS", (236.22, 160.02, 0), (123.6, 104.6, 90))
R("R20", "10k", "+3V3", "BARO_CS", (307.34, 160.02, 0), (132.9, 107.6, 90))
R("R21", "10k", "+3V3", "HIGHG_CS", (365.76, 160.02, 0), (120.6, 107.6, 90))

# ---- flash and radio
P("U7", "Memory_Flash:W25Q128JVS", "W25Q128JVSIQ", "Package_SO:SOIC-8_5.3x5.3mm_P1.27mm",
  {"1": "FLASH_CS", "2": "MEM_MISO", "3": "FLASH_WP_HOLD", "4": "GND", "5": "MEM_MOSI", "6": "MEM_SCK",
   "7": "FLASH_WP_HOLD", "8": "+3V3"}, (248.92, 204.47, 0), (132.9, 126, 0), mpn="W25Q128JVSIQ")
C("C22", "100n", "+3V3", "GND", (271.78, 199.39, 0), (136.4, 122.0, 180))
R("R22", "10k", "+3V3", "FLASH_CS", (226.06, 228.6, 0), (129.4, 121.8, 90))
R("R24", "10k", "+3V3", "FLASH_WP_HOLD", (243.84, 228.6, 0), (133.2, 130.6, 0))
P("U8", "RF_Module:RFM95W-915S2", "RFM95W-915S2", "RF_Module:HOPERF_RFM9XW_SMD",
  {"1": "GND", "8": "GND", "10": "GND", "2": "MEM_MISO", "3": "MEM_MOSI", "4": "MEM_SCK", "5": "LORA_CS",
   "6": "LORA_RST", "7": NC, "9": "RF_MOD", "11": NC, "12": NC, "13": "+3V3", "14": "LORA_DIO0", "15": NC,
   "16": NC}, (317.5, 205.74, 0), (147, 117.5, 90), mpn="RFM95W-915S2")
C("C23", "100n", "+3V3", "GND", (281.94, 199.39, 0), (146, 107.2, 90))
C("C24", "10u", "+3V3", "GND", (281.94, 217.17, 0), (142.4, 106.2, 0), fp=C0805)
R("R23", "10k", "+3V3", "LORA_CS", (261.62, 228.6, 0), (150.2, 128.6, 90))
C("C25", "DNP", "RF_MOD", "GND", (337.82, 201.93, 0), (152.58, 107.41, 180), dnp=True)
R("R25", "0", "RF_MOD", "RF_ANT", (350.52, 198.12, 90), (154, 106.9, 90),
  note="Series part of an optional matching network")
C("C26", "DNP", "RF_ANT", "GND", (363.22, 201.93, 0), (155.42, 106.39, 0), dnp=True)
P("J7", "Connector:Conn_Coaxial", "SMA 915 MHz", "Connector_Coaxial:SMA_Amphenol_132289_EdgeMount",
  {"1": "RF_ANT", "2": "GND"}, (381.0, 198.12, 0), (154, 102.84, 90), mpn="Amphenol RF 132289")

# ---- GPS connector, buzzer, status LED
P("J6", "Connector_Generic_MountingPin:Conn_01x05_MountingPin", "GPS (u-blox)",
  "Connector_JST:JST_GH_SM05B-GHS-TB_1x05-1MP_P1.25mm_Horizontal",
  {"1": "+3V3", "2": "GPS_TX", "3": "GPS_RX", "4": "GPS_PPS", "5": "GND", "MP": "GND"},
  (55.88, 149.86, 0), (119.3, 146.9, 0), mpn="JST SM05B-GHS-TB")
P("BZ1", "Device:Buzzer", "CPT-9019S-SMT", "Buzzer_Beeper:Buzzer_CUI_CPT-9019S-SMT",
  {"1": "VSYS", "2": "BUZZ_N"}, (160.02, 198.12, 0), (144, 144.4, 0), mpn="CPT-9019S-SMT")
R("R28", "1k", "VSYS", "BUZZ_N", (147.32, 198.12, 0), (151.4, 142.0, 270), fp=R0603,
  note="Discharges the piezo so it sees a square wave")
P("Q4", "Transistor_FET:AO3400A", "AO3400A", "Package_TO_SOT_SMD:SOT-23",
  {"1": "BUZZER", "2": "GND", "3": "BUZZ_N"}, (144.78, 214.63, 0), (153.4, 146.2, 180), mpn="AO3400A")
R("R27", "100k", "BUZZER", "GND", (132.08, 218.44, 0), (156.6, 146.6, 270))
R("R26", "1k", "LED", "LED_A", (187.96, 200.66, 0), (160.5, 143.2, 0))
P("D5", "Device:LED", "GREEN (status)", LED0603, {"1": "GND", "2": "LED_A"}, (187.96, 208.28, 90), (163.6, 143.2, 180))

# ---- test points, mounting holes
TESTPOINTS = ["VBAT", "VSYS", "+3V3", "PYRO_V", "DROGUE_G", "MAIN_G", "UART_TX", "UART_RX", "GND"]
for i, net in enumerate(TESTPOINTS):
    P("TP%d" % (i + 1), "Connector:TestPoint", net, "TestPoint:TestPoint_Pad_D1.5mm", {"1": net},
      (22.86 + (i % 5) * 17.78, 195.58 + (i // 5) * 17.78, 0), (161.0 + i * 3.5, 147.6, 0), in_bom=False)
for i, (hx, hy) in enumerate([(110, 104), (196, 104), (110, 146), (196, 146)]):
    P("H%d" % (i + 1), "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", {},
      (25.4 + i * 20.32, 231.14, 0), (hx, hy, 0), in_bom=False)

# ---- drawn wires on the schematic: pin names or points; bends go horizontal first
WIRES = [
    ["J1.2", "Q1.5"], ["Q1.4", "R1.1"], ["Q1.1", "D2.2"], ["D3.1", (114.3, 27.94), (114.3, 38.1)],
    ["D2.1", (127.0, 38.1)], ["R2.2", "R3.1"], [(76.2, 45.72), "C1.1", (91.44, 45.72)],
    ["C3.1", "U1.3"], ["U1.2", (143.51, 45.72), (143.51, 40.64)], ["U1.5", "L1.1"],
    ["U1.6", "C4.1"], ["C4.2", (176.53, 40.64)],
    ["U1.1", (167.64, 53.34), (190.5, 53.34), (190.5, 40.64)], ["L1.2", (205.74, 40.64)],
    [(254.0, 27.94), (302.26, 27.94)], ["R4.2", "R5.1"], [(261.62, 35.56), (276.86, 35.56)],
    ["R6.2", "D4.2"],
    ["J5.A5", (81.28, 86.36)], ["J5.B5", (71.12, 88.9)],
    ["R17.2", (142.24, 152.4)], ["R18.2", "SW2.1"],
    ["U8.9", "R25.1"], ["R25.2", "J7.1"],
    ["R28.1", (147.32, 191.77), (157.48, 191.77), "BZ1.1"],
    ["Q4.3", "R28.2"], ["BZ1.2", (157.48, 204.47), (147.32, 204.47)],
    [(127.0, 214.63), "Q4.1"], ["R26.2", "D5.2"],
    ["U8.1", (314.96, 223.52), (320.04, 223.52), "U8.10"], ["U8.8", (317.5, 223.52)],
    ["U5.3", (331.47, 118.11), (331.47, 123.19)], ["U5.8", (331.47, 120.65)], ["U5.9", (331.47, 123.19)],
    ["U6.2", (394.97, 118.11), (394.97, 125.73)], ["U6.4", (394.97, 120.65)], ["U6.5", (394.97, 123.19)],
    ["U6.11", (394.97, 125.73)],
]
for X in CHANNEL_X:
    WIRES += [[(X + 12.7, 60.96), (X + 55.88, 60.96)], [(X + 38.1, 60.96), (X + 38.1, 66.04)],
              [(X + 17.78, 71.12), (X + 30.48, 71.12)], [(X + 55.88, 68.58), (X + 68.58, 68.58)]]

# net labels and power symbols on drawn wires: (net, x, y, direction the text or symbol points)
LABELS = [
    ("BAT_IN", 35.56, 38.1, "tag"), ("Q1_G", 50.8, 45.72, "right"), ("VBAT", 63.5, 38.1, "up"), ("VSYS", 127.0, 38.1, "up"),
    ("VBAT_SENSE", 91.44, 45.72, "right"), ("VSYS", 137.16, 40.64, "up"), ("SW", 168.91, 40.64, "tag"),
    ("BST", 167.64, 43.18, "tagdown"), ("+3V3", 205.74, 40.64, "up"),
    ("PYRO_V", 254.0, 27.94, "left"), ("ARM_SENSE", 276.86, 35.56, "right"), ("ARM_LED_A", 302.26, 35.56, "tagdown"),
    ("CC1", 53.34, 86.36, "tag"), ("CC2", 53.34, 88.9, "tagdown"),
    ("EN", 135.89, 152.4, "tag"), ("BOOT", 179.07, 152.4, "tagdown"),
    ("RF_MOD", 331.47, 198.12, "tag"), ("RF_ANT", 368.3, 198.12, "tag"),
    ("VSYS", 147.32, 191.77, "up"), ("BUZZ_N", 148.59, 204.47, "tagdown"), ("BUZZER", 127.0, 214.63, "left"),
    ("LED_A", 187.96, 204.47, "tagdown"), ("GND", 317.5, 223.52, "down"), ("GND", 331.47, 123.19, "down"),
    ("GND", 394.97, 125.73, "down"),
]
for X, n in zip(CHANNEL_X, ("DROGUE", "MAIN")):
    LABELS += [(n + "_N", X + 24.13, 60.96, "tag"), (n + "_G", X + 18.415, 71.12, "tag"),
               ("CONT_" + n, X + 68.58, 68.58, "right")]

BLOCKS = [  # title, x1, y1, x2, y2
    ("Battery input, reverse polarity protection, USB or battery select", 13, 13, 130, 62),
    ("3.3 V buck regulator", 133, 13, 216, 62),
    ("Arming switch and parachute deployment channels", 219, 13, 407, 92),
    ("USB-C programming port", 13, 66, 113, 126),
    ("ESP32-S3 module", 116, 66, 216, 172),
    ("External GPS", 13, 130, 113, 172),
    ("Sensors on SPI bus A", 219, 96, 407, 172),
    ("Log flash and LoRa radio on SPI bus B", 219, 176, 407, 243),
    ("Test points and mounting holes", 13, 176, 113, 243),
    ("Buzzer and status LED", 116, 176, 216, 243),
]
NOTES = [
    (14, 248, "Design notes", True),
    (14, 254, "1. Igniter current path: battery, Q1, VBAT, arming switch on J2, PYRO_V, igniter, Q2 or Q3, GND. Two separate breaks, so one off part is enough to stop it.", False),
    (14, 259, "2. R8 and R12 hold the MOSFET gates low while the ESP32 pins float at power up. C27 and C28 stop the arming step from lifting the gates.", False),
    (14, 264, "3. Q1 is ahead of everything. Without it a reversed battery would push current through the igniters and the Q2 and Q3 body diodes.", False),
    (14, 269, "4. All dividers are 100k over 33k, ratio 4.03. Current through a connected igniter during the continuity check is V / 133k.", False),
    (14, 274, "5. D2 and D3 pick the higher of battery and USB. D2 also stops C2 from discharging into the battery side during a firing.", False),
    (14, 279, "6. C25 and C26 are not fitted. They are places for tuning the antenna match.", False),
]

# ---- board copper drawn by hand: (net, layer, points, width)
TRACKS = [
    ("USB_DP", "F.Cu", [(124.0, 133.75), (124.0, 135.2), (131.05, 135.2), (131.45, 135.6), (131.45, 136.86)], 0.2),
    ("USB_DN", "F.Cu", [(122.73, 133.75), (122.73, 135.2), (123.13, 135.6), (129.15, 135.6), (129.55, 136.0), (129.55, 136.86)], 0.2),
    ("USB_DN", "F.Cu", [(129.55, 139.14), (129.55, 140.4), (130.25, 141.1), (130.25, 142.31)], 0.2),
    ("USB_DN", "F.Cu", [(131.25, 142.31), (131.25, 143.55), (130.25, 143.55), (130.25, 142.31)], 0.2),
    ("USB_DP", "F.Cu", [(131.45, 139.14), (131.45, 141.05)], 0.2),
    ("USB_DP", "F.Cu", [(130.75, 142.31), (130.75, 141.05), (131.75, 141.05), (131.75, 142.31)], 0.2),
    ("RF_ANT", "F.Cu", [(154, 102.84), (154, 106.39)], "rf"),
    ("RF_ANT", "F.Cu", [(154, 106.39), (154.94, 106.39)], "rf"),
    ("RF_MOD", "F.Cu", [(154, 107.41), (154, 109.97)], "rf"),
    ("RF_MOD", "F.Cu", [(154, 107.41), (153.06, 107.41)], "rf"),
    ("SW", "F.Cu", [(161.86, 133), (158.19, 133)], 0.6),
    ("SW", "F.Cu", [(160.42, 135.8), (158.6, 134.2)], 0.3),
    ("BST", "F.Cu", [(161.8625, 133.95), (161.8625, 135.3), (161.38, 135.8)], 0.3),
    ("Q1_G", "F.Cu", [(173.975, 120.1), (173.975, 121.39)], 0.25),
    ("+3V3", "F.Cu", [(164.14, 133.95), (165.6, 133.95)], 0.3),
    ("GND", "F.Cu", [(173.97, 122.41), (174.72, 122.2)], 0.3),
    ("+3V3", "F.Cu", [(126.0, 107.79), (126.0, 106.41)], 0.25),
    ("+3V3", "F.Cu", [(128.89, 106.5), (128.64, 106.25), (127.66, 106.25)], 0.25),
    ("GND", "F.Cu", [(126.5, 106.41), (126.5, 106.9), (126.75, 107.15), (126.75, 108.5), (126.43, 108.82), (126.0, 108.82)], 0.2),
    ("+3V3", "F.Cu", [(136.09, 102.9), (135.75, 103.24), (135.75, 104.74)], 0.2),
    ("+3V3", "F.Cu", [(137.49, 105.0), (136.26, 105.0)], 0.2),
    ("GND", "F.Cu", [(116.3, 105.9), (116.3, 106.7)], 0.3),
    ("EN", "F.Cu", [(111.4, 139.09), (112.4, 139.09)], 0.2),
    ("EN", "B.Cu", [(112.4, 139.09), (114.2, 137.3), (137.0, 137.3), (137.5, 136.8), (137.5, 136.6)], 0.2),
    ("EN", "F.Cu", [(137.5, 136.6), (138.6, 136.6)], 0.2),
    ("LED", "F.Cu", [(121.46, 133.75), (121.46, 135.15)], 0.2),
    ("LED", "B.Cu", [(121.46, 135.15), (122.1, 135.8), (147.0, 135.8), (154.4, 143.2), (158.6, 143.2)], 0.2),
    ("LED", "F.Cu", [(158.6, 143.2), (159.99, 143.2)], 0.2),
    ("VBUS", "F.Cu", [(130.5, 136.86), (130.5, 137.95)], 0.5),
    ("PYRO_V", "F.Cu", [(191.0, 128.89), (191.0, 127.7)], 0.3),
]
for dy, n in ((0, "DROGUE"), (12, "MAIN")):
    TRACKS += [(n + "_G", "F.Cu", [(184.56, 125.97 + dy), (184.5, 127.7 + dy)], 0.3),
               (n + "_G", "F.Cu", [(183.11, 127.7 + dy), (184.5, 127.7 + dy)], 0.3),
               (n + "_G", "F.Cu", [(184.5, 127.7 + dy), (185.6, 127.7 + dy)], 0.3),
               (n + "_N", "F.Cu", [(187.2, 127.69 + dy), (187.2, 125.8 + dy)], 0.3),
               ("CONT_" + n, "F.Cu", [(187.2, 128.71 + dy), (188.5, 128.71 + dy)], 0.2)]
VIAS = [("EN", 112.4, 139.09), ("EN", 137.5, 136.6), ("LED", 121.46, 135.15), ("LED", 158.6, 143.2),
        ("VBUS", 130.5, 137.95), ("PYRO_V", 191.0, 127.7), ("GND", 174.72, 122.2), ("+3V3", 165.6, 133.95), ("+3V3", 155.9, 130.6), ("+3V3", 155.0, 130.6), ("+3V3", 155.9, 135.4),
        ("+3V3", 155.0, 135.4), ("+3V3", 153.9, 132.85), ("+3V3", 153.0, 132.85)]

# copper pours: net, layers, outline, name
VBAT_POLY = [(170.6, 119.7), (173.6, 119.7), (173.6, 123.1), (175.3, 123.1), (175.3, 116.9), (185.5, 116.9),
             (185.5, 107.9), (197.3, 107.9), (197.3, 111.4), (189.0, 111.4), (189.0, 122.2), (178.1, 122.2),
             (178.1, 126.4), (170.6, 126.4)]
VBAT_POLY_BACK = [(170.6, 119.7), (175.9, 119.7), (175.9, 116.9), (185.5, 116.9), (185.5, 107.9), (197.3, 107.9),
                  (197.3, 111.4), (189.0, 111.4), (189.0, 122.2), (178.1, 122.2), (178.1, 126.4), (170.6, 126.4)]
PYRO_POLY = [(189.6, 112.0), (198.6, 112.0), (198.6, 122.9), (189.6, 122.9)]
PYRO_POLY_INNER = [(189.6, 112.0), (198.6, 112.0), (198.6, 135.0), (189.6, 135.0)]
POURS = [
    ("BAT_IN", ["F.Cu", "B.Cu"], [(170.8, 111.3), (175.3, 111.3), (175.3, 119.2), (170.8, 119.2)], "BAT_IN"),
    ("VBAT", ["F.Cu"], VBAT_POLY, "VBAT"),
    ("VBAT", ["B.Cu"], VBAT_POLY_BACK, "VBAT_BACK"),
    ("PYRO_V", ["F.Cu"], PYRO_POLY, "PYRO_TOP"),
    ("PYRO_V", ["In2.Cu", "B.Cu"], PYRO_POLY_INNER, "PYRO"),
    ("DROGUE_N", ["F.Cu"], [(185.2, 123.6), (196.4, 123.6), (196.4, 126.4), (185.2, 126.4)], "DROGUE_N"),
    ("MAIN_N", ["F.Cu"], [(185.2, 135.6), (196.4, 135.6), (196.4, 138.4), (185.2, 138.4)], "MAIN_N"),
    ("VSYS", ["F.Cu"], [(161.7, 124.0), (169.5, 124.0), (169.5, 130.7), (165.0, 130.7), (165.0, 133.35),
                        (163.3, 133.35), (163.3, 128.7), (161.7, 128.7)], "VSYS"),
    ("+3V3", ["F.Cu"], [(152.6, 130.0), (156.5, 130.0), (156.5, 136.0), (152.6, 136.0)], "3V3_OUT"),
]
# via arrays that tie the pours on two layers together: net, x0, y0, columns, rows, pitch
VIA_ARRAYS = [("VBAT", 170.95, 121.0, 3, 3, 0.75), ("VBAT", 174.55, 123.9, 1, 3, 0.8), ("VBAT", 187.0, 109.0, 3, 4, 0.9), ("VBAT", 178.5, 118.0, 6, 3, 0.9),
              ("BAT_IN", 171.3, 115.9, 5, 1, 0.8)]
for dy in (0, 12):
    VIA_ARRAYS += [("GND", 181.3, 123.6 + dy, 3, 3, 0.8)]
    TRACKS += [("GND", "F.Cu", [(183.9, 124.35 + dy), (182.2, 124.35 + dy)], 1.6)]

ANTENNA_EDGE = 106.3     # no copper left of this x, keeps the ESP32 antenna area clear
RF_NETS = ["RF_MOD", "RF_ANT"]
POWER_NETS = ["VBUS", "VBAT", "VSYS", "PYRO_V", "BAT_IN", "SW", "DROGUE_N", "MAIN_N"]
RAIL_NETS = ["+3V3", "GND"]

SILK = [("BATTERY 2S", 187.6, 102.2, 0, 1.0), ("ARM SW", 191.6, 106.6, 0, 0.9), ("DROGUE", 189.6, 118.4, 90, 0.9),
        ("MAIN", 190.2, 133.2, 90, 0.9), ("LORA 915", 161.6, 108.0, 0, 0.9), ("GPS", 119.3, 142.9, 0, 0.9),
        ("RST", 140.3, 134.2, 0, 0.8), ("BOOT", 146.0, 134.2, 0, 0.8), ("ARMED", 188.0, 143.0, 0, 0.8),
        ("STAT", 163.6, 141.6, 0, 0.8), ("ROCKET FLIGHT COMPUTER  REV A", 163.0, 139.6, 0, 1.0)]

TP_SILK = {"DROGUE_G": "GD", "MAIN_G": "GM", "UART_TX": "TX", "UART_RX": "RX", "PYRO_V": "PYRO", "+3V3": "3V3"}


def nets():
    out = {}
    for p in PARTS:
        for pin, n in p["pins"].items():
            if n:
                out.setdefault(n, []).append((p["ref"], pin))
    return out


if __name__ == "__main__":
    for net, conns in sorted(nets().items()):
        print("%-14s %2d  %s%s" % (net, len(conns), " ".join(r + "." + p for r, p in conns),
                                   "   <-- one pin only" if len(conns) < 2 else ""))
