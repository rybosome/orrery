#!/bin/bash
set -eu
src=$(cd "$(dirname "$0")" && pwd)
out=$1
w=${2:-4096}
tile=${3:-0}
threads=${THREADS:-8}
export PYTHONDONTWRITEBYTECODE=1
py=${PYTHON:-python3}
mkdir -p "$out"
"$py" "$src/controls.py" "$out" ${CUSTOM:+"$CUSTOM"}
clang++ -O3 -std=c++17 -ffp-contract=off -pthread "$src/terrain.cpp" -o "$out/terrain"
if [ "$w" -gt 0 ]; then
 "$out/terrain" "$w" "$out/maps" "$threads"
 "$py" "$src/bake.py" "$out/maps" --master
fi
if [ "$tile" -gt 0 ]; then
 while read -r name lon lat size;do
   east=$("$py" -c "print(90+$lon)")
   "$out/terrain" "$tile" "$out/$name" "$threads" "$lon" "$lat" "$size"
   "$py" "$src/bake.py" "$out/$name" --master --tile-east "$east" --tile-lat "$lat" --tile-km "$size"
 done < "$src/sites.txt"
fi
