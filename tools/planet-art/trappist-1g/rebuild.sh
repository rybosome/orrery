#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd -P)
out=${1:?Pass a new absolute output path outside the repository}
export PYTHON=${PYTHON:-python3} PYTHONOPTIMIZE=0
shift
if [[ $# -gt 1 ]]; then
  echo "Pass one optional JSON file exported from Blender" >&2
  exit 2
fi
if [[ $# == 1 ]]; then set -- --controls "$1"; fi
"$PYTHON" -B "$src/bake.py" "$out" --sizes 12288 4096 5120 --samples 4 --threads "${THREADS:-9}" "$@"
"$PYTHON" -B "$src/runtime.py" "$out"
