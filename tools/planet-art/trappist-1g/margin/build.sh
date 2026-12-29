#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
target="${1:?supply a new output directory}"
"${PYTHON:-python3}" -B "$here/../workspace.py" "$target"
work="$target/.home"
mkdir "$work"
trap 'rm -f "$work/grid" "$work/mesh.bin"' EXIT
export HOME="$work"
export THREADS="${THREADS:-5}"
"${CXX:-clang++}" -std=c++17 -O3 -ffp-contract=off "$here/contact.cpp" -o "$work/grid"
"$work/grid" "$work/mesh.bin" "${PITCH:-0.92}" "$THREADS"
"${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" -b --factory-startup --disable-autoexec -t "$THREADS" --python-exit-code 1 -P "$here/sculpt.py" -- "$target" "$work/mesh.bin" "${PITCH:-0.92}" "${WIDTH:-1920}" "${SAMPLES:-44}" "${VIEWS:-matched,reverse,close,relief,overhead}" "${DEVICE:-CPU}"
