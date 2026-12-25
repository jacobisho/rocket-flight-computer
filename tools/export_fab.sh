#!/bin/zsh
# Write fab/ (gerbers, drill, BOM, positions, schematic PDF) and renders/ from the saved KiCad files.
set -e
cd "${0:A:h}/.."
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
N=rocket_flight_computer
rm -rf fab renders
mkdir -p fab/gerbers renders
{
$K pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.SilkS,B.SilkS,Edge.Cuts \
  -o fab/gerbers/ hardware/$N.kicad_pcb
$K pcb export drill --excellon-separate-th -o fab/gerbers/ hardware/$N.kicad_pcb
$K pcb export pos --format csv --units mm --side both -o fab/positions.csv hardware/$N.kicad_pcb
$K sch export bom --fields 'Reference,Value,Footprint,MPN,Notes,${QUANTITY}' --labels 'Refs,Value,Footprint,MPN,Notes,Qty' \
  --group-by Value,Footprint,MPN --exclude-dnp -o fab/bom.csv hardware/$N.kicad_sch
$K sch export pdf -o fab/schematic.pdf hardware/$N.kicad_sch
$K pcb render --side top --zoom 1.5 --background opaque --quality high --width 1800 --height 1000 -o renders/top.png hardware/$N.kicad_pcb
$K pcb render --side bottom --zoom 1.5 --background opaque --quality high --width 1800 --height 1000 -o renders/bottom.png hardware/$N.kicad_pcb
$K pcb render --side top --rotate "-40,0,25" --perspective --zoom 1.0 --background opaque --quality high --width 1800 --height 1100 -o renders/angled.png hardware/$N.kicad_pcb
} 2>/dev/null
ls fab fab/gerbers renders
