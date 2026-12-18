#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
in="$1"
out="$2"
mkdir -p "$out"
opts=()
if [[ "${PACK:-0}" == 1 ]]; then opts+=(--pack); fi
if [[ "${SAVE:-1}" == 0 ]]; then opts+=(--no-save); fi
if [[ "${PORTFOLIO:-0}" == 1 ]]; then opts+=(--portfolio); fi
width="$3"; samples="$4"; views="$5"; shift 5
export HOME="${BLEND_HOME:-$(cd "$out" && pwd)/.home}"
mkdir -p "$HOME"
exec "${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" -b --factory-startup --disable-autoexec -t "${THREADS:-7}" --python-exit-code 1 -P "$src/assemble.py" -- --root "$in" --out "$out" --size "$width" --samples "$samples" --views "$views" ${opts[@]+"${opts[@]}"} "$@"
