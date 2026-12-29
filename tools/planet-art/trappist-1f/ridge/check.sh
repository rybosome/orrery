#!/usr/bin/env bash
set -euo pipefail
src="$(cd "$(dirname "$0")" && pwd)"
out="$(cd "${1:?set the existing output directory}" && pwd)"
"${PYTHON:-python3}" -B "$src/../workspace.py" --existing "$out"
export HOME="${RIDGE_HOME:-$out/.private}"
mkdir -p "$HOME"
exec "${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" -b --factory-startup --disable-autoexec "$out/Pressure-ridge.blend" -t "${THREADS:-5}" --python-exit-code 1 -P "$src/check.py" -- "$out"
