#!/bin/bash
set -euo pipefail
dest=${1:?output directory}
width=${2:-4096}
src=$(cd "$(dirname "$0")"; pwd)
python=${PYTHON:-python3}
mkdir -p "$dest"
clang++ -std=c++17 -ffp-contract=off -O3 "$src/sky.cpp" -o "$dest/sky"
"$dest/sky" "$dest" "$width" "${THREADS:-6}" "${@:3}"
"$python" -B "$src/pack.py" "$dest" "$width" "${@:3}"
