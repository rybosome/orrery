#!/usr/bin/env bash
set -euo pipefail
src="$(cd "$(dirname "$0")" && pwd)"
target="$(cd "${1:?supply the built margin folder}" && pwd)"
fresh="$(cd "${2:?supply a separate source rebuild folder}" && pwd)"
for path in "$target" "$fresh"; do
  "${PYTHON:-python3}" -B "$src/../workspace.py" --existing "$path"
done
[[ "$target" != "$fresh" ]] || { echo "Pass two distinct builds" >&2; exit 2; }
export HOME="$target/.home"
mkdir -p "$HOME"
"${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" -b --factory-startup --disable-autoexec "$target/Last-spur.blend" -t "${THREADS:-5}" --python-exit-code 1 -P "$src/check.py" -- "$target"
node "$src/compare.cjs" "$target" "$fresh"
