#!/bin/zsh
# Run every check on the saved design. Nothing is regenerated. Exit code is not zero if anything fails.
cd "${0:A:h}/.."
export OMP_NUM_THREADS=2
KICAD=/Applications/KiCad/KiCad.app/Contents
K=$KICAD/MacOS/kicad-cli
KPY=$KICAD/Frameworks/Python.framework/Versions/3.9/bin/python3
PY=${PYTHON:-python3}
N=rocket_flight_computer
mkdir -p build
bad=()
step() { echo; echo "== $1"; shift; "$@" || bad+=("$1 $2 $3"); }
quiet() { "$@" 2>/dev/null; }

step "schematic rules (ERC)" quiet $K sch erc --severity-all --exit-code-violations -o build/erc.rpt hardware/$N.kicad_sch
step "board rules (DRC), unconnected nets, board against schematic: errors" \
  quiet $K pcb drc --severity-error --schematic-parity --exit-code-violations -o build/drc.rpt hardware/$N.kicad_pcb
echo; echo "== DRC warnings, listed only"
quiet $K pcb drc --severity-warning -o build/drc_warnings.rpt hardware/$N.kicad_pcb >/dev/null
grep "^\[" build/drc_warnings.rpt | sort | uniq -c
rm -f build/board.json
step "read the finished board" quiet $KPY tools/export_board.py
step "pins.h against the board" $PY tools/check_pins.py
step "layout" $PY tools/check_layout.py
step "circuit simulation" $PY sim/run_sims.py
step "tests" $PY -m pytest -q -p no:cacheprovider tests
[[ "$1" == full ]] && step "compile the bring-up sketch" zsh tools/build_firmware.sh
echo
if (( ${#bad} )); then print -l "FAILED:" $bad; exit 1; fi
echo "ALL CHECKS PASSED"
