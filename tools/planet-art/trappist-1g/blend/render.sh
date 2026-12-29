#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
in="${1:?Supply path to bake}"
out="${2:?Supply path to output}"
width="$3"; samples="$4"; views="$5"; shift 5
"${PYTHON:-python3}" -B "$src/../workspace.py" "$out"
export HOME="${BLEND_HOME:-$(cd "$out" && pwd)/.home}"
mkdir -p "$HOME"
exec "${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" -b --factory-startup --disable-autoexec -t "${THREADS:-7}" --python-exit-code 1 -P "$src/assemble.py" -- --root "$in" --out "$out" --size "$width" --samples "$samples" --device "${DEVICE:-CPU}" --views "$views" "$@"
