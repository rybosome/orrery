#!/usr/bin/env bash
# Reproduce the external model and optional review gallery using local tools.
set -euo pipefail
usage() {
  echo 'Usage: bash tools/planet-art/trappist-1b/rebuild.sh /absolute/new/output [geography.hpp]'
  echo 'Set MAPS_ONLY=1 for textures only. Overrides: PYTHON, CXX, BLENDER, THREADS.'
}
if [[ ${1:-} == --help ]]; then usage; exit 0; fi
if (( $# < 1 || $# > 2 )); then usage >&2; exit 2; fi
src=$(cd "$(dirname "$0")" && pwd -P)
repo=$(cd "$src/../../.." && pwd -P)
python_bin=${PYTHON:-python3}
blender_bin=${BLENDER:-blender}
compiler=${CXX:-clang++}
threads=${THREADS:-12}
mode=${MAPS_ONLY:-0}
export PYTHONDONTWRITEBYTECODE=1
export PYTHONOPTIMIZE=0

fail() { echo "$*" >&2; exit 2; }
require() { command -v "$1" >/dev/null || fail "Missing program: $1"; }
[[ $mode == 0 || $mode == 1 ]] || fail "MAPS_ONLY must be 0 or 1"
[[ $threads =~ ^[1-9][0-9]*$ ]] && (( threads <= 256 )) || fail "THREADS must be between 1 and 256"
require "$compiler"
require "$python_bin"
"$python_bin" -c 'import numpy, PIL, tifffile'
if [[ $mode == 0 ]]; then
  require "$blender_bin"
  require node
  require ffmpeg
  [[ -f "$repo/scripts/planet-preview.mjs" ]] || fail 'Missing Orrery preview'
  (cd "$repo" && node -e 'require("@playwright/test").chromium.launch().then(browser => browser.close())') \
    || fail "Install the checkout dependencies and Playwright Chromium before a full build"
  out=$("$python_bin" "$src/prepare.py" --full -- "$@")
else
  out=$("$python_bin" "$src/prepare.py" -- "$@")
fi
echo "Building under $out"
case "$(uname -m)" in
  arm64|aarch64) arch=-mcpu=native ;;
  *) arch=-march=native ;;
esac
"$compiler" -std=c++17 -O3 -ffast-math "$arch" -pthread "$out/src/terrain.cpp" -o "$out/terrain"
{
  "$out/terrain" 16384 "$out/maps" "$threads"
  "$python_bin" "$src/bake.py" "$out/maps" --master
  "$out/terrain" 4096 "$out/tile" "$threads" -7 13 1400
  "$python_bin" "$src/bake.py" "$out/tile" --tile-km 1400 --tile-lat 13 --master
  "$out/terrain" 4096 "$out/crest" "$threads" 31 14 2750
  "$python_bin" "$src/bake.py" "$out/crest" --tile-km 2750 --tile-lat 14 --master
} 2>&1 | tee "$out/terrain.log"
"$python_bin" "$src/runtime.py" "$out/maps" "$out/web/4k" 4096 --jpeg-normal --quality 93
"$python_bin" "$src/runtime.py" "$out/maps" "$out/web/8k" 8192 --jpeg-normal --quality 96
"$python_bin" "$src/verify.py" "$out"
if [[ $mode == 1 ]]; then exit 0; fi

"$blender_bin" -b --factory-startup -t 10 --python-exit-code 1 -P "$out/src/blender.py" -- \
  --maps "$out/maps" --out "$out/blender" --size 2880 --samples 24 --gain 1.15 \
  --views matched,breach,approach,limb,oblique,arc,detail,full,quarter,grazing,far,north,south,clay,albedo,distant,east,west,reverse,crest,highlands,fracture,vents,rays,raking \
  --save --tile "$out/tile" -7 13 1400 --tile "$out/crest" 31 14 2750 \
  --dice 1.15 --relief 4.3 --ls .5 --phase 53 --breach-gain 1.22 --breach-phase 65 --approach-gain 1.29 \
  --shot crest 32.3 15.7 1280 60 --shot highlands 23 -18 2800 67 --shot fracture -6.85 13.10 485 71 \
  --shot vents 166 22 3600 66 --shot rays 4.3 -36 2260 60 --pack --portfolio 2>&1 | tee "$out/blender.log"
"$blender_bin" -b "$out/blender/TRAPPIST-1b.blend" -t 10 --python-exit-code 1 -P "$src/reopen.py" \
  2>&1 | tee "$out/review/reopen.log"
"$python_bin" "$src/pixels.py" "$out"

capture_stations() {
  node "$src/preview.mjs" --repo "$repo" --maps "$out/web/$1" --out "$out/$2" --size 1664 \
    --normal-scale 1.7 --roughness 1 --blender --phase 53 --views "$3" 2>&1 | tee "$out/$2.log"
}
capture_stations 8k orrery matched,default,full,quarter,grazing,far,north,south,seam,seam-detail,distant,detail,breach,east,west,unlit-normal
capture_stations 4k orrery-4k matched,full,far,grazing,breach,detail,distant
for step in sheets contact present atlas gallery; do "$python_bin" "$src/$step.py" "$out"; done
echo "Open $out/review.html"
