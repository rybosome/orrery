#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
input=${1:?Pass a folder containing TRAPPIST-1g.blend and matched.png}
out=${2:?Pass a fresh audit output folder}
"${PYTHON:-python3}" -B "$src/../workspace.py" "$out"
export HOME="${BLEND_HOME:-$(cd "$out" && pwd)/.home}"
mkdir -p "$HOME"
"${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" -b --factory-startup --disable-autoexec -t "${THREADS:-7}" "$input/TRAPPIST-1g.blend" --python-exit-code 1 -P "$src/reopen.py" -- "$out"
node "$src/compare.cjs" "$input/matched.png" "$out/reopened.png" > "$out/compare.json"
cat "$out/compare.json"
