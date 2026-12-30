#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
"${PYTHON:-python3}" -B "$here/../workspace.py" --existing "${1:?Supply the completed scene directory}"
dest=$1
scratch="${SCRATCH:-$dest}"
export HOME=$(mktemp -d "$scratch/local.XXXXXXXX")
"${BLENDER:-blender}" -b --factory-startup --disable-autoexec "$dest/Last-light.blend" -t "${THREADS:-3}" --python-exit-code 1 -P "$here/audit.py" -- "$dest"
PACK=0 VIEWS=matched THREADS="${REBUILD_THREADS:-2}" bash "$here/build.sh" "$dest/rebuild"
"${CXX:-clang++}" -std=c++17 -pthread -O3 -ffp-contract=off "$here/cut.cpp" -o "$HOME/cut"
"$HOME/cut" "$HOME/data.bin" "${PITCH:-.057}" "${REBUILD_THREADS:-2}"
"${PYTHON:-python3}" "$here/profiles.py" "$HOME/data.bin" "$dest"
rm -f "$HOME/data.bin" "$HOME/cut"
node "$here/display.mjs" "$dest"
node "$here/compare.mjs" "$dest" "$dest/rebuild"
