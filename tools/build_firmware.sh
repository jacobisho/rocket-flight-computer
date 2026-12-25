#!/bin/zsh
# Compile the bring-up sketch. Add "upload <port>" to also flash a connected board.
set -e
cd "${0:A:h}/.."
FQBN="esp32:esp32:esp32s3:CDCOnBoot=cdc,FlashSize=8M"
nice arduino-cli compile --jobs 2 --warnings all --fqbn "$FQBN" --build-path build/firmware \
  --build-property "compiler.cpp.extra_flags=-I$PWD/firmware" firmware/bringup
[[ "$1" == upload ]] && arduino-cli upload --fqbn "$FQBN" --build-path build/firmware -p "$2" firmware/bringup || true
