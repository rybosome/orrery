#!/usr/bin/env bash
set -euo pipefail
src="$(cd "$(dirname "$0")" && pwd)"
out="${1:?set an external output folder}"
"${PYTHON:-python3}" -B "$src/../workspace.py" "$out"
out="$(cd "$out" && pwd)"
export HOME="${RIDGE_HOME:-$out/.private}"
mkdir -p "$HOME"
exec "${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" -b --factory-startup --disable-autoexec -t "${THREADS:-5}" --python-exit-code 1 -P "$src/model.py" -- "$out" "${WIDTH:-1920}" "${SAMPLES:-32}" "${VIEWS:-matched,overhead,reverse}" "${DEVICE:-CPU}"
