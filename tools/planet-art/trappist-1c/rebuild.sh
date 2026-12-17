#!/usr/bin/env bash
# Keep every bake, executable, frame and log in an isolated external build.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 PYTHONOPTIMIZE=0

usage() {
  cat <<'EOF'
Usage: bash tools/planet-art/trappist-1c/rebuild.sh /absolute/new/output [edited/geography.hpp]
Set MAPS_ONLY=1 for terrain, bakes, both export sizes and verification.
Set RESUME=1 on an existing build. Use STAGES="blender reopen" for selected steps.
Stages: terrain bake runtime verify blender reopen preview startup pair scales review
The optional pair stage needs B_PRODUCTION. See README.md for overrides.
EOF
}
fail() { printf 'rebuild: %s\n' "$*" >&2; exit 2; }
if [[ $# -eq 0 || ${1:-} == --help ]]; then usage; exit 0; fi
[[ $# -le 2 && -n $1 ]] || fail "Expected an output folder and optionally an edited header."
source_dir=$(cd "$(dirname "$0")" && pwd -P)
resume=${RESUME:-0}
mode=${MAPS_ONLY:-0}
[[ $resume == 0 || $resume == 1 ]] || fail "RESUME must be 0 or 1"
[[ $mode == 0 || $mode == 1 ]] || fail "MAPS_ONLY must be 0 or 1"

PHASE=${PHASE:-39}
JUNCTION_PHASE=${JUNCTION_PHASE:-51}
GAIN=${GAIN:-1.08}
SUN_ANGLE=${SUN_ANGLE:-4.02}
RELIEF=${RELIEF:-3.5}
LS=${LS:-.40}
NORMAL_SCALE=${NORMAL_SCALE:-1.75}
DICE=${DICE:-1.15}
SIZE=${SIZE:-2880}
SAMPLES=${SAMPLES:-24}
CAPTURE_SIZE=${CAPTURE_SIZE:-1664}
THREADS=${THREADS:-12}
BLENDER_THREADS=${BLENDER_THREADS:-10}
python_bin=${PYTHON:-python3}
blender_bin=${BLENDER:-blender}
node_bin=${NODE:-node}
repo=${ORRERY:-$(cd "$source_dir/../../.." && pwd -P)}
b=${B_PRODUCTION:-}

plan="terrain bake runtime verify blender reopen preview startup pair scales review"
if [[ $mode == 1 ]]; then
  [[ -z ${STAGES:-} ]] || fail "Choose either MAPS_ONLY=1 or STAGES."
  plan="terrain bake runtime verify"
fi
stages=${STAGES:-$plan}
stages=${stages//,/ }
for step in $stages; do
  case "$step" in
    terrain|bake|runtime|verify|blender|reopen|preview|startup|pair|scales|review) ;;
    *) fail "Unknown stage $step" ;;
  esac
done
require() { command -v "$1" >/dev/null || fail "Missing program: $1"; }
require "$python_bin"
[[ $THREADS =~ ^[1-9][0-9]*$ && $BLENDER_THREADS =~ ^[1-9][0-9]*$ ]] &&
  (( THREADS <= 256 && BLENDER_THREADS <= 256 )) || fail "Use 1–256 threads."
case "$(uname -m)" in
  arm64|aarch64) arch=-mcpu=native ;;
  *) arch=-march=native ;;
esac
case " $stages " in *" terrain "*) require "${CXX:-clang++}" ;; esac
case " $stages " in
  *" blender "*|*" scales "*|*" reopen "*) require "$blender_bin" ;;
esac
case " $stages " in *" reopen "*) require ffmpeg ;; esac
case " $stages " in
  *" preview "*|*" startup "*)
    require "$node_bin"
    [[ -f "$repo/scripts/planet-preview.mjs" ]] || fail "Missing Orrery preview"
    (cd "$repo" && "$node_bin" -e 'require("@playwright/test").chromium.launch().then(browser => browser.close())') \
      || fail "Install the checkout dependencies and Playwright Chromium"
    ;;
esac
if [[ -n $b && " $stages " == *" pair "* ]]; then
  require "$blender_bin"
  require "$node_bin"
  [[ -f "$b/blender/TRAPPIST-1b.blend" && -d "$b/web/8k" && -d "$b/web/4k" ]] || fail "Check B_PRODUCTION"
fi
"$python_bin" -c 'import hashlib, numpy, PIL, tifffile; assert hasattr(hashlib, "file_digest")'
prepare=("$source_dir/prepare.py")
if [[ $resume == 1 ]]; then prepare+=(--resume); fi
out=$("$python_bin" "${prepare[@]}" -- "$@")
src="$out/src"
settings() {
  for key in PHASE JUNCTION_PHASE GAIN SUN_ANGLE RELIEF LS NORMAL_SCALE DICE SIZE SAMPLES CAPTURE_SIZE; do
    printf '%s=%q\n' "$key" "${!key}"
  done
}
if [[ $resume == 0 ]]; then
  settings > "$src/settings.txt"
elif [[ "$(settings)" != "$(cat "$src/settings.txt")" ]]; then
  fail "Start a fresh build for changed visual parameters. See src/settings.txt inside the existing build."
fi
printf 'Build %s\nStages %s\n' "$out" "$stages"

stage_terrain() {
  "${CXX:-clang++}" -std=c++17 -O3 -ffast-math "$arch" -pthread "$src/terrain.cpp" -o "$out/terrain"
  "$out/terrain" 16384 "$out/maps" "$THREADS"
  "$out/terrain" 4096 "$out/tile" "$THREADS" 6.6 -.28 1300
  "$out/terrain" 4096 "$out/crest" "$THREADS" -25 16 2600
  "${CXX:-clang++}" -std=c++17 -O3 -ffast-math "$arch" -pthread -DDETAILED_INSET "$src/terrain.cpp" -o "$out/detail"
  "$out/detail" 4096 "$out/notch" "$THREADS" 7.1 -.6 300
}
stage_bake() {
  "$python_bin" "$src/bake.py" "$out/maps" --master
  "$python_bin" "$src/bake.py" "$out/tile" --master --tile-east 6.6 --tile-lat -.28 --tile-km 1300
  "$python_bin" "$src/bake.py" "$out/crest" --master --tile-east -25 --tile-lat 16 --tile-km 2600
  "$python_bin" "$src/bake.py" "$out/notch" --master --tile-east 7.1 --tile-lat -.6 --tile-km 300
}
export_maps() {
  local name=$1 width=$2 quality=$3 folder
  [[ ! -f "$out/web/$name/material.json" ]] || return 0
  [[ ! -e "$out/web/$name" ]] || fail "Unexpected incomplete $out/web/$name."
  folder=$(mktemp -d "$out/.stages/$name.XXXXXX")
  "$python_bin" "$src/runtime.py" "$out/maps" "$folder" "$width" --jpeg-normal \
    --quality "$quality" --normal-quality 97 --phase "$PHASE" --normal-scale "$NORMAL_SCALE" --roughness 1
  mv "$folder" "$out/web/$name"
}
stage_runtime() {
  mkdir -p "$out/web"
  export_maps 4k 4096 93
  export_maps 8k 8192 96
}
stage_verify() {
  "$python_bin" "$src/verify.py" "$out" --strict
  "$python_bin" "$src/slopes.py" "$out" | tee "$out/slopes.log"
  "$python_bin" "$src/registration.py" "$out"
}
stage_blender() {
  "$blender_bin" -b --factory-startup -t "$BLENDER_THREADS" --python-exit-code 1 -P "$src/blender.py" -- \
    --maps "$out/maps" --out "$out/blender" --save --pack --portfolio \
    --size "$SIZE" --samples "$SAMPLES" --dice "$DICE" --phase "$PHASE" --gain "$GAIN" \
    --sun-angle "$SUN_ANGLE" --relief "$RELIEF" --ls "$LS" --junction-phase "$JUNCTION_PHASE" \
    --tile "$out/tile" 6.6 -.28 1300 --tile "$out/crest" -25 16 2600 --tile "$out/notch" 7.1 -.6 300 \
    --views matched,junction,notch,detail,crest,full,quarter,grazing,far,north,south,east,west,reverse,clay,albedo,distant,approach,limb,seam,oblique,raking
}
stage_reopen() {
  "$blender_bin" -b "$out/blender/TRAPPIST-1c.blend" --disable-autoexec -t "$BLENDER_THREADS" \
    --python-exit-code 1 -P "$src/reopen.py"
  "$python_bin" "$src/pixels.py" "$out"
}
capture() {
  local name=$1 maps=$2 scale=$3 radius=$4 views=$5 folder
  shift 5
  [[ ! -f "$out/$name/capture.json" ]] || return 0
  [[ ! -e "$out/$name" ]] || fail "Unexpected incomplete $out/$name."
  folder=$(mktemp -d "$out/.stages/$name.XXXXXX")
  "$node_bin" "$src/preview.mjs" --repo "$repo" --maps "$maps" --out "$folder" --blender \
    --size "$CAPTURE_SIZE" --normal-scale "$scale" --radius-km "$radius" --roughness 1 \
    --phase "$PHASE" --views "$views" "$@"
  mv "$folder" "$out/$name"
}
stage_preview() {
  local views=matched,junction,detail,crest,full,quarter,grazing,far,north,south,east,west,reverse,seam-detail,distant,unlit-normal,focus,notch
  capture orrery "$out/web/8k" "$NORMAL_SCALE" 6995 "$views" --junction-phase "$JUNCTION_PHASE"
  capture orrery-4k "$out/web/4k" "$NORMAL_SCALE" 6995 "$views" --junction-phase "$JUNCTION_PHASE"
  capture orrery-warm "$out/web/4k" "$NORMAL_SCALE" 6995 "$views" --junction-phase "$JUNCTION_PHASE" --warm
  capture orrery-warm-8k "$out/web/8k" "$NORMAL_SCALE" 6995 "$views" --junction-phase "$JUNCTION_PHASE" --warm
}
stage_startup() {
  capture startup "$out/web/4k" "$NORMAL_SCALE" 6995 matched,distant,focus --warm --startup
}
stage_pair() {
  local folder
  if [[ ! -f "$out/b-blender/comparison.json" ]]; then
    [[ ! -e "$out/b-blender" ]] || fail "Unexpected incomplete $out/b-blender."
    folder=$(mktemp -d "$out/.stages/b-blender.XXXXXX")
    "$blender_bin" -b "$b/blender/TRAPPIST-1b.blend" --disable-autoexec -t "$BLENDER_THREADS" \
      --python-exit-code 1 -P "$src/b-pair.py" -- --out "$folder" \
      --phase "$PHASE" --gain "$GAIN" --sun-angle "$SUN_ANGLE" --size 1920 --samples 16
    mv "$folder" "$out/b-blender"
  fi
  capture b-orrery "$b/web/8k" 1.7 7119 matched,quarter,distant,focus --surface b
  capture b-orrery-warm "$b/web/8k" 1.7 7119 matched,quarter,distant,focus --warm --surface b
  capture b-scene-4k "$b/web/4k" 1.7 7119 matched,quarter,distant,focus --warm --surface b
}
# Compare modeled elevation with the exaggerated portfolio at equal framing.
stage_scales() {
  local relief folder
  for relief in 1 "$RELIEF"; do
    folder="$out/scale-$relief"
    [[ ! -f "$folder/approach.png" ]] || continue
    "$blender_bin" -b --factory-startup -t "$BLENDER_THREADS" --python-exit-code 1 -P "$src/blender.py" -- \
      --maps "$out/maps" --out "$folder" --size 1280 --samples 10 \
      --gain "$GAIN" --phase "$PHASE" --relief "$relief" --ls "$LS" --sun-angle "$SUN_ANGLE" \
      --junction-phase "$JUNCTION_PHASE" --dice 1.5 \
      --tile "$out/tile" 6.6 -.28 1300 --tile "$out/crest" -25 16 2600 --tile "$out/notch" 7.1 -.6 300 \
      --views matched,detail,junction,approach
  done
}
stage_review() {
  if [[ -n ${WORK:-} ]]; then
    "$python_bin" "$src/present.py" "$out" --work "$WORK" --passes "${PASSES:-}"
  else
    "$python_bin" "$src/present.py" "$out" --passes none
  fi
  "$python_bin" "$src/color.py" "$out" > "$out/review/color.txt"
  "$python_bin" "$src/audit.py" "$out"
}

for step in $stages; do
  if [[ $step == pair && -z $b ]]; then continue; fi
  marker="$out/.stages/$step.done"
  if [[ -f "$marker" ]]; then
    case "${STAGES:+explicit}.$step" in
      explicit.verify|explicit.reopen|explicit.review) ;;
      *) printf 'Already completed %s\n' "$step"; continue ;;
    esac
  fi
  printf '\n%s  %s\n' "$(date -u +%FT%TZ)" "$step"
  "stage_$step" 2>&1 | tee "$out/$step.log"
  date -u +%FT%TZ > "$marker"
done
