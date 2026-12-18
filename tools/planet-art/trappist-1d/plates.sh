#!/bin/bash
# Layout of intact frames. All inputs refer to images in this build or the project.
# The two numeric coordinates after a pipe locate the center in source pixels.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd -P)
[[ $src == */src ]] || { echo "Use rebuild.sh with an external build" >&2; exit 2; }
cd "$src/.."
work="${WORK:-$PWD}"
mkdir -p .cache/swift review
swiftc -module-cache-path "$PWD/.cache/swift" src/plates.swift -o .cache/layout
sheet(){
  local name="$1"
  shift
  .cache/layout "review/$name.png" "$@"
}
s="$work/environment"
b="$s/b-44.png"
c="$s/c-44.png"
d=blender/matched.png
sheet benchmark 2 970 954 'approved/C4b-bronze.png=C4b    /    Blue Slate with Bronze|604.17,625.57,0.73231' "$d=Cycles    /    The Cleft"
if [[ -f $b && -f $c ]]; then
sheet siblings 3 660 650 "$b=b     The Drowned Ring" "$c=c     The Crossing" "$d=d     The Cleft"
sheet relative 3 590 568 "$b=b    /    7,119 km|511.6,512.1,0.54639" "$c=c    /    6,995 km|510.81,512.68,0.53615" "$d=d    /    5,026 km|1440,1440,0.1374"
GRAY=1 sheet blind 3 184 178 "$b|511.6,512.1,0.16070" "$c|510.81,512.68,0.16048" "$d|1440,1440,0.05723443"
fi
sheet study 2 784 523 'approved/R4-sunken-rim.png=R4    /    The broken rim' 'blender/wedge.png=At the matched phase' 'approved/O2-low-pass.png=O2    /    Low pass' 'blender/approach.png=From 210 km' 'approved/N1-bronze.png=N1    /    Northern crater' 'blender/bronze.png=The excavated rock'
sheet structures 2 768 510 'blender/pass.png=Southwest approach' 'blender/shelf.png=Overhead' 'blender/bronze.png=Northern crater' 'blender/opposite.png=Back along the ground track'
sheet native 2 594 380 'blender/pass.png=Southern remnant|338,1442' 'blender/scarp.png=Surviving rim|1513,810' 'blender/wedge.png=Eastern ledges|1760,885' 'blender/bronze.png=Terraces|1380,720' "$d=Western shoulder|1560,948" "$d=Southern steps|1745,1860"
sheet lighting 3 508 508 'blender/full.png=Full' 'blender/quarter.png=Quarter' 'blender/reverse.png=Reverse' 'blender/far.png=Far side' 'blender/north.png=North' 'blender/south.png=South'
sheet hemispheres 3 484 484 'blender/west.png=West' 'blender/far.png=Far side' 'blender/east.png=East' 'blender/grazing.png=Grazing' 'blender/clay.png=Clay' 'blender/albedo.png=Unlit'
sheet scale 2 650 430 'scale-1/wedge.png=Physical height' 'blender/wedge.png=3.2× display' 'scale-1/pass.png=Physical height' 'blender/pass.png=3.2× display'
sheet scene-look 2 734 517 'scene-6k/startup.png=Startup' 'scene-6k/focus.png=6K    /    In Orrery' 'scene/focus.png=4K    /    In Orrery' 'scene-6k/no-post.png=6K    /    Diagnostic without postprocessing'
sheet web-check 3 490 488 'orrery-4k/matched.png=4K    /    Neutral' 'orrery-white/matched.png=Warm star    /    White tint' 'orrery-warm/matched.png=Warm star    /    Cool tint' 'orrery-warm/quarter.png=Stock quarter' 'experiment/quarter.png=Twilight test' 'orrery-warm/reverse.png=Stock reverse'
sheet resolution 3 482 280 'orrery-4k/focus.png=4K    /    Focus|1110,820' 'orrery-6k/focus.png=6K    /    Focus|1110,820' 'orrery-8k/focus.png=8K    /    Focus|1110,820' 'orrery-4k/detail.png=4K    /    Bend|957,724' 'orrery-6k/detail.png=6K    /    Bend|957,724' 'orrery-8k/detail.png=8K    /    Bend|957,724' 'orrery-4k/bronze.png=4K    /    Bronze|968,533' 'orrery-6k/bronze.png=6K    /    Bronze|968,533' 'orrery-8k/bronze.png=8K    /    Bronze|968,533'
if [[ -f "$s/b-44-web/matched.png" && -f "$s/c-44-web/matched.png" ]]; then
sheet family-warm 3 525 515 "$s/b-44-web/matched.png=b   /   Warm" "$s/c-44-web/matched.png=c   /   Warm" 'orrery-warm-6k/matched.png=d   /   Warm'
fi
sheet shader 3 458 458 'orrery-warm/matched.png=Stock' 'orrery-warm/quarter.png=Stock' 'orrery-warm/reverse.png=Stock' 'experiment/matched.png=Test' 'experiment/quarter.png=Test' 'experiment/reverse.png=Test'
# Render and compressed-pixel inspection sheets
source src/settings.env
all=()
for key in ${VIEWS//,/ }; do all+=("blender/$key.png=$key"); done
sheet blender-review 5 355 342 "${all[@]}"
for profile in orrery-4k orrery-warm orrery-6k orrery-warm-6k orrery-8k orrery-warm-8k; do
  items=()
  for key in ${WEBVIEWS//,/ }; do items+=("$profile/$key.png=$key"); done
  sheet "$profile-review" 6 255 248 "${items[@]}"
done
sheet atlas 1 1640 820 'maps/albedo.png=Unlit albedo    /    West to east    ·    North up'
sheet masks 3 498 246 'maps/crust.png=Crust' 'maps/lava.png=Burial' 'maps/scarp.png=Scarps' 'maps/young.png=Young impacts' 'maps/talus.png=Talus' 'maps/ejecta.png=Ejecta' 'tile/relic.png=Remnant   /   Wedge' 'crest/bronze.png=Bronze   /   North' 'tile/roughness.png=Roughness   /   Wedge'
sheet channels 3 447 285 'web/4k/albedo.jpg=4K   /   Color|1199,977' 'web/4k/normal.jpg=4K   /   OpenGL|1199,977' 'web/4k/roughness.png=4K   /   Roughness|1199,977' 'web/6k/albedo.jpg=6K   /   Color|1799,1456' 'web/6k/normal.jpg=6K   /   OpenGL|1799,1456' 'web/6k/roughness.png=6K   /   Roughness|1799,1456' 'web/8k/albedo.jpg=8K   /   Color|2398,1941' 'web/8k/normal.jpg=8K   /   OpenGL|2398,1941' 'web/8k/roughness.png=8K   /   Roughness|2398,1941'
sheet oblique 2 818 545 'approved/N1-bronze.png=N1   /   Northern crater' 'review/bronze-oblique.png=38° off vertical' 'approved/O2-low-pass.png=O2   /   Low pass' 'blender/pass.png=Lower sun   /   210 km altitude'
sheet limbs 3 460 318 'blender/north.png=North|832,832' 'blender/seam.png=180°|832,832' 'blender/south.png=South|832,832' 'blender/matched.png=Terminator|430,1350' 'blender/quarter.png=Lit limb|1906,1052' 'blender/grazing.png=Grazing|1490,812'
