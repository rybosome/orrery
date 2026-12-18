#!/bin/bash
set -eu
src=$(cd "$(dirname "$0")" && pwd)
in=${1:?path to scene-inputs}
root=${2:?path to output tree}
backend=${DEVICE:-CPU}
export THREADS=${THREADS:-8}
mkdir -p "$root"
views=matched,approach,strait,pinch,clear-strait,quarter,detail,summits,clear,south-coast,opposite,full,grazing,crescent,thin,east,west,shift,north,south,distant,shelf,swell,overcast,night,midnight,reverse,far,seam,south-lit,north-lit,raking,shore,cut,blade,pair,shadow,shadow-off,shadow-clear,clay,albedo,no-air,no-glint,bare,low,high,warm,no-shadow,ground,only-clouds,air,clear-quarter,clear-approach,bare-glint,clear-pinch,clear-pair
PACK=1 PORTFOLIO=1 bash "$src/blend/build.sh" "$in" "$root/blender" 2520 24 "$views" --device "$backend" --dice 1.5
bash "$src/blend/reopen.sh" "$root/blender" "$root/reopen"
SAVE=0 bash "$src/blend/build.sh" "$in" "$root/physical" 1080 7 matched,approach,strait,pinch,summits --device "$backend" --relief 1 --slope 1 --dice 1.5
