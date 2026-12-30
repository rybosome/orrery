#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
dest=${1:?Supply output directory}
"${PYTHON:-python3}" -B "$here/../workspace.py" "$dest"
dest=$(cd "$dest" && pwd)
scratch="${SCRATCH:-$dest}"
work=$(mktemp -d "$scratch/local.XXXXXXXX")
trap 'rm -f "$work/cut" "$work/data.bin"' EXIT
export HOME="$work"
export THREADS="${THREADS:-3}"
"${CXX:-clang++}" -std=c++17 -pthread -O3 -ffp-contract=off "$here/cut.cpp" -o "$work/cut"
"$work/cut" "$work/data.bin" "${PITCH:-.057}" "$THREADS"
export PACK="${PACK:-1}"
"${BLENDER:-blender}" -b --factory-startup --disable-autoexec -t "$THREADS" --python-exit-code 1 -P "$here/light.py" -- "$dest" "$work/data.bin" "${WIDTH:-1536}" "${SAMPLES:-36}" "${VIEWS-matched,reverse,high,albedo,clay,overhead,close}" "${DEVICE:-CPU}"
