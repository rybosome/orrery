#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
input=${1:?Supply the bake folder with both surface sets}
out=${2:?Supply a fresh output directory for the Cycles project and renders}
export BLEND_HOME="${BLEND_HOME:-$out/.home}"
views=matched,window,region,approach,windowFull,windowLow,windowReverse,glints,upper,lower,bite,outcrops,far,full,quarter,grazing,reverse,distant,day,east,west,north,south,seam,seamDetail,joinStep,joinFull,joinBack,clay,clayWindow,albedo,albedoWindow
bash "$src/render.sh" "$input" "$out" 1440 16 "$views" --relief 1 --dice 1.85 --portfolio --save
bash "$src/reopen.sh" "$out" "$out/reopen"
bash "$src/render.sh" "$input" "$out/native" 1440 16 matched,window,approach --portfolio --dice 1.85 --facet 1 --inset-facet 1 --frost 0
bash "$src/render.sh" "$input" "$out/direct" 1440 16 matched,window,approach --portfolio --dice 1.85 --sky 0 --gain 0.7155
