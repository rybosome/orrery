#!/usr/bin/env bash
# Bake the portable Cycles inputs and the complete set of web candidates.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
out=${1:?Pass a NEW absolute destination outside the checkout}
export PYTHON=${PYTHON:-python3} PYTHONDONTWRITEBYTECODE=1 THREADS=${THREADS:-7}
"$PYTHON" "$src/stage.py" "$out" "${@:2}"
src="$out/src"
if [ "$#" -gt 1 ]; then export CUSTOM="$out/controls.json"; else unset CUSTOM; fi
bash "$src/ground.sh" "$out" 16384 4096
bash "$src/weather/build.sh" "$out/sky" 8192
bash "$src/weather/build.sh" "$out/sky/strait" 4096 -44.85 -8.70 3050
"$PYTHON" "$src/scene_inputs.py" "$out" "$out/scene-inputs"
for width in 2048 4096 6144 8192; do
  side=2048
  if [ "$width" = 2048 ]; then side=1024; fi
  "$PYTHON" "$src/runtime.py" "$out" "$out/web/$((width/1024))k" "$width" "$width" "$side"
done
"$PYTHON" "$src/mixed.py" "$out/web"
"$PYTHON" "$src/audit.py" "$out" > "$out/review/terrain.json"
"$PYTHON" "$src/weather/audit.py" "$out/sky" > "$out/review/weather.json"
"$PYTHON" "$src/encoding.py" "$out" > "$out/review/opacity.json"
