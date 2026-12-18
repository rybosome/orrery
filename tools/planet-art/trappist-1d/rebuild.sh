#!/usr/bin/env bash
# Stage all outputs in an external folder. The staged script can also run
# specific steps directly from a standalone build after the checkout moves.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 PYTHONOPTIMIZE=0
export PYTHON=${PYTHON:-python3}
source_dir=$(cd "$(dirname "$0")" && pwd -P)
steps="maps audit render physical reopen edges perspective previews scenes measure plates review catalog"
usage(){
  echo "From checkout: bash tools/planet-art/trappist-1d/rebuild.sh /absolute/new/output [edited/geography.hpp]"
  echo "From staged build: ORRERY=/path/to/checkout bash src/rebuild.sh STEP ..."
  echo "Set MAPS_ONLY=1 for maps and audit, or STAGES for a space-separated list."
  echo "Use RESUME=1 with an existing output path. Available stages: prepare $steps"
}
fail(){ echo "$*" >&2; exit 2; }
if [[ $# -eq 0 || $1 == --help ]]; then usage; exit 0; fi
if [[ $source_dir != */src ]]; then
  [[ $# -le 2 ]] || fail "Provide a destination and optionally a Blender header"
  export ORRERY=$(cd "${ORRERY:-$source_dir/../../..}" && pwd -P)
  [[ ${RESUME:-0} =~ ^[01]$ && ${MAPS_ONLY:-0} =~ ^[01]$ ]] || fail "Use 0 or 1 for RESUME and MAPS_ONLY"
  if [[ ${MAPS_ONLY:-0} == 1 ]]; then
    [[ -z ${STAGES:-} ]] || fail "Choose MAPS_ONLY or STAGES"
    steps="maps audit"
  fi
  plan=${STAGES:-$steps}
  read -ra stages <<< "${plan//,/ }"
  for stage in "${stages[@]}"; do
    [[ " prepare $steps " == *" $stage "* ]] || fail "Unknown stage $stage"
  done
  prepare=("$source_dir/prepare.py")
  if [[ ${RESUME:-0} == 1 ]]; then prepare+=(--resume); fi
  out=$("$PYTHON" -B "${prepare[@]}" -- "$@")
  exec bash "$out/src/rebuild.sh" "${stages[@]}"
fi

cd "$source_dir/.."
mkdir -p .stages review
source src/settings.env
bl="${BLENDER:-blender}"
if [[ -z ${BLENDER:-} && -x /Applications/Blender.app/Contents/MacOS/Blender ]]; then
  bl=/Applications/Blender.app/Contents/MacOS/Blender
fi
threads=${BLENDER_THREADS:-10}
node="${NODE:-node}"
[[ $THREADS =~ ^[1-9][0-9]*$ && $threads =~ ^[1-9][0-9]*$ ]] || fail "Expected positive thread counts"
cycles(){
  mkdir -p .cache/.thumbnails/large
  HOME="$PWD/.cache" "$bl" -b --factory-startup -t "$threads" --python-exit-code 1 -P src/blender.py -- \
    --maps maps "${shader[@]}" "${tiles[@]}" "$@"
}
preview(){
  local size="$1" dir="$2" list="$3"
  shift 3
  "$node" src/preview.mjs --repo "$ORRERY" --blender --phase 44 --radius-km 5026 --normal-scale 1.6 \
    --size "$webSize" --maps "web/$size" --out "$dir" --views "$list" "$@" > "$dir.log" 2>&1
}
for part in "$@"; do
  case "$part" in
    previews|scenes|review)
      [[ -f "${ORRERY:?Set ORRERY to a checkout with dependencies}/package.json" ]] || fail "Missing checkout" ;;
  esac
  if [[ -f ".stages/$part.done" ]]; then
    case "$part" in
      audit|measure|plates|review|catalog|reopen) ;;
      *) echo "Already finished $part"; continue ;;
    esac
  fi
  case "$part" in
    prepare) : ;;
    maps) test ! -e maps && test ! -e web || exit 1
          bash src/maps.sh > maps.log 2>&1 ;;
    render) test ! -e blender || exit 1
            cycles --out blender "${final[@]}" > blender.log 2>&1 ;;
    physical) cycles --out scale-1 "${physical[@]}" > scale-1.log 2>&1 ;;
    reopen) HOME="$PWD/.cache" "$bl" -b blender/TRAPPIST-1d.blend --disable-autoexec -t "$threads" \
              --python-exit-code 1 -P src/reopen.py > reopen.log 2>&1
            "$PYTHON" -B src/pixels.py . ;;
    audit) "$PYTHON" -B src/verify.py . --strict
           for name in registration slopes joins; do "$PYTHON" -B "src/$name.py" . > "$name.log"; done ;;
    edges) "$PYTHON" -B src/edgeviews.py . --blender "$bl" --threads "$threads" > edgeviews.log 2>&1 ;;
    perspective) HOME="$PWD/.cache" "$bl" -b blender/TRAPPIST-1d.blend --disable-autoexec -t "$threads" \
                  --python-exit-code 1 -P src/perspective.py > perspective.log 2>&1 ;;
    previews)
      preview 4k orrery-4k "$WEBVIEWS"
      preview 4k orrery-warm "$WEBVIEWS" "${light[@]}"
      preview 4k startup matched,focus,distant "${light[@]}" --startup
      preview 6k orrery-6k "$WEBVIEWS"
      preview 6k orrery-warm-6k "$WEBVIEWS" "${light[@]}"
      preview 6k startup-6k matched,focus,distant "${light[@]}" --startup
      preview 8k orrery-8k "$WEBVIEWS"
      preview 8k orrery-warm-8k "$WEBVIEWS" "${light[@]}"
      preview 4k orrery-white matched,focus,quarter,reverse,full,grazing --warm
      preview 4k experiment matched,focus,quarter,reverse,full,grazing "${light[@]}" --test-terminator ;;
    scenes)
      for size in 4k 6k; do
        dir=scene
        if [ "$size" = 6k ]; then dir=scene-6k; fi
        "$node" src/scene-check.mjs --maps web/"$size" --out "$dir" --repo "$ORRERY" \
          --tint c6e2ff --offset-deg 43.876 --normal-scale 1.6 > "$dir.log" 2>&1
      done
      rc=0
      "$node" src/scene-mips.mjs --repo "$ORRERY" --maps web/8k --out scene-8k > scene-8k.log 2>&1 || rc=$?
      if [[ ( $rc != 0 && $rc != 2 ) || ! -f scene-8k/mips.json ]]; then fail "Inspect 8K decoder status $rc"; fi
      if [[ $rc == 2 ]]; then echo "8K startup rejected. See scene-8k/mips.json"; fi ;;
    measure) "$PYTHON" -B src/measure.py . | tee measure.log
             if [[ -f scene/focus.png && -f scene-6k/focus.png ]]; then "$PYTHON" -B src/focus.py .; fi
             if [[ -f blender/matched.png ]]; then
               "$PYTHON" -B src/palette.py approved/C4b-bronze.png blender/matched.png > review/color.txt
             fi ;;
    plates) bash src/plates.sh > plates.log 2>&1 ;;
    review) "$PYTHON" -B src/gallery.py . --work "${WORK:-$PWD}" --passes "${PASSES:-}"
            "$node" src/gallery-check.mjs . "$ORRERY" | tee gallery-check.log ;;
    catalog) "$PYTHON" -B src/catalog.py . ;;
    *) fail "Unknown step $part" ;;
  esac
  touch ".stages/$part.done"
  echo "Finished $part"
done
