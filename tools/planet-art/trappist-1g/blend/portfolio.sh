#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
input=${1:?Supply the bake folder with all three surface sets}
out=${2:?Supply a fresh output directory for the Cycles project and renders}
export BLEND_HOME="${BLEND_HOME:-$out/.home}"
views=matched,window,region,approach,edge,edgeLow,edgeReverse,flight,raking,backlight,far,full,quarter,grazing,reverse,distant,day,east,west,north,south,seam,seamDetail,joinStep,joinEdge,joinBack,clay,clayEdge,albedo
bash "$src/render.sh" "$input" "$out" 2160 16 "$views" --relief 1 --dice 1.4 --portfolio --save
bash "$src/reopen.sh" "$out" "$out/reopen"
bash "$src/render.sh" "$input" "$out/enhanced" 1440 10 edge,edgeLow,edgeReverse,flight,raking,backlight --relief 2.5 --dice 1.4
