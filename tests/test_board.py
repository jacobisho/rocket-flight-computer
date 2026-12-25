"""Tests of the checking tools themselves: known answers, and mistakes made on purpose."""
import json
import math
import os
import re
import sys

import pytest
from scipy.special import ellipk

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for sub in ("calc", "tools"):
    sys.path.insert(0, os.path.join(ROOT, sub))
import budget as B
import check_layout as L
import check_pins
import rf_trace as RF

HEADER = os.path.join(ROOT, "firmware", "pins.h")
BOARD = os.path.join(ROOT, "build", "board.json")


def test_field_solver_against_exact_stripline():
    # A thin strip midway between two ground planes has an exact answer.
    w, h = 0.30, 0.20
    k = math.tanh(math.pi * w / (4 * h))
    exact = 4 * RF.EPS0 * ellipk(k * k) / ellipk(1 - k * k)
    solved = RF.capacitance(w, 1.0, h, 0, 1.0, 40, top=2 * h)
    assert solved == pytest.approx(exact, rel=0.02)


def test_field_solver_is_near_the_coplanar_formula():
    z = RF.field_solver(0.34, t=0)[0]
    assert z == pytest.approx(RF.closed_form(0.34)[0], rel=0.05)


def test_copper_resistance_of_a_plain_strip():
    square = lambda x0, x1: [{"outer": [[x0, 110], [x1, 110], [x1, 112], [x0, 112]], "holes": []}]
    L.load({"pads": [{"ref": "A", "pin": "1", "net": "N", "at": [110.5, 111], "shapes": {"F.Cu": square(110, 111)}, "hole": False},
                     {"ref": "B", "pin": "1", "net": "N", "at": [131.5, 111], "shapes": {"F.Cu": square(131, 132)}, "hole": False}],
            "tracks": [], "vias": [], "zones": [{"net": "N", "layer": "F.Cu", "name": "", "polys": square(110, 132)}]})
    r, _ = L.resistance("N", L.pad("A", "1"), L.pad("B", "1"))
    assert r == pytest.approx(L.RHO * 20e-3 / (2e-3 * 35e-6), rel=0.03)      # rho L / A


def test_ipc2221_against_published_example():
    # The usual worked example: 1 A, 10 C, 1 oz outer layer needs about 0.30 mm (12 mil).
    assert B.ipc2221_width(1.0, 10) == pytest.approx(0.30, abs=0.01)


def test_every_igniter_number_is_on_the_safe_side():
    assert B.continuity_current() < B.I_TEST / 100
    assert B.continuity_current(r_top=0) < B.I_TEST / 100
    assert B.igniter_current(B.V_EMPTY, max(B.R_MATCH)) > 2 * B.I_ALLFIRE
    assert B.boot_gate_voltage() < B.VTH_MIN / 2


def test_pins_match_board():
    assert check_pins.main(HEADER, BOARD) == 0


@pytest.mark.parametrize("name,wrong", [("FIRE_MAIN", 18), ("IMU_CS", 42), ("LED", 35), ("VBAT_SENSE", 16)])
def test_wrong_pin_is_caught(tmp_path, name, wrong):
    text = re.sub(r"(#define PIN_%s\s+)\d+" % name, r"\g<1>%d" % wrong, open(HEADER).read())
    bad = tmp_path / "pins.h"
    bad.write_text(text)
    assert check_pins.main(str(bad), BOARD) == 1


def test_swapped_nets_on_board_are_caught(tmp_path):
    board = json.load(open(BOARD))
    for p in board["pads"]:
        if p["ref"] == "U3" and p["net"] in ("FIRE_MAIN", "FIRE_DROGUE"):
            p["net"] = "FIRE_MAIN" if p["net"] == "FIRE_DROGUE" else "FIRE_DROGUE"
    bad = tmp_path / "board.json"
    bad.write_text(json.dumps(board))
    assert check_pins.main(HEADER, str(bad)) == 1
