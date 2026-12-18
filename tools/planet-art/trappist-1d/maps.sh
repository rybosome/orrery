#!/bin/bash
# Execute in a fresh external build only. All products live inside the target.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
src=$(cd "$(dirname "$0")" && pwd -P)
[[ $src == */src ]] || { echo "Use rebuild.sh with a fresh external directory" >&2; exit 2; }
root=$(dirname "$src")
cd "$root"
py="${PYTHON:-python3}"
w=${WIDTH:-16384}
n=${SURVEY:-4096}
t=${THREADS:-11}
mkdir -p review web
arch=-mcpu=native
if [[ $(uname -m) != arm64 ]]; then arch=-march=native; fi
clang++ -std=c++17 -O3 -ffast-math "$arch" -pthread src/terrain.cpp -o terrain
./terrain "$w" maps "$t"
"$py" -B src/bake.py maps --master
"$py" -B src/runtime.py maps web/4k 4096 --jpeg-normal --quality 94 --normal-quality 97 --normal-scale 1.6
if (( w >= 8192 )); then
  "$py" -B src/runtime.py maps web/8k 8192 --jpeg-normal --quality 96 --normal-quality 97 --normal-scale 1.6
  "$py" -B src/runtime.py maps web/6k 6144 --jpeg-normal --quality 95 --normal-quality 97 --normal-scale 1.6
fi
survey(){
  ./terrain "$n" "$1" "$t" "$2" "$3" "$4"
  "$py" -B src/bake.py "$1" --master --tile-east "$2" --tile-lat "$3" --tile-km "$4"
}
survey tile 16.92 4.69 1600
survey crest 8 35.6 1600
survey notch 16.48 5.32 360
survey outcrop 14 1.54 300
