#!/bin/zsh
# Rebuild everything from tools/design.py: libraries, schematic, board, routing, fab files, renders.
# Routing takes a few minutes. Any failed step stops the script.
set -e
setopt pipefail
cd "${0:A:h}"
KICAD=/Applications/KiCad/KiCad.app/Contents
KPY=$KICAD/Frameworks/Python.framework/Versions/3.9/bin/python3
PY=${PYTHON:-python3}
mkdir -p ../build
$PY gen_lib.py
$PY gen_sch.py
$KPY gen_pcb.py 2>/dev/null
$KPY route.py ${PASSES:-50} > ../build/route.log 2>&1 || { tail -5 ../build/route.log; exit 1; }
zsh export_fab.sh
