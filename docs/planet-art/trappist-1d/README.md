# TRAPPIST-1 d · The Cleft

[Approved globe](approved/C4b-bronze.png) · [Orrery scene](../../trappist-1d.png) · [Rebuild and edit](../../../tools/planet-art/trappist-1d/README.md) · [All seven briefs](../trappist-1.md)

![Blue Slate with Bronze, the approved C4b globe at left, beside the displaced surface rendered in Cycles](benchmark.jpg)

## What to preserve

Follow the dark plain south from the wide northern opening. It narrows between a broad western highland and a much thinner eastern one. A wedge of pale rock forces the plain to turn west, double back and break into a few short steps. That turn should still identify d at 150 pixels across in grayscale. The flecks of bronze beside the upper crater are a discovery for a closer look.

The original **Boundary World** brief imagined a fringe of frost. **Nightfall** tested a pale edge near the dark side, **Black Cape** a broad volcanic rise and **The Cleft** a split in the highlands. The bend held up as the camera moved. A second round cooled the rock colors and brought a small warm accent from Nightfall into the northern opening. The approved globe is **C4b · Blue Slate with Bronze**. Both names describe colors. The composition of the rock is unknown.

For a new study, frame the whole disk against black with north up and the light from the right. Leave long stretches of quiet blue-black ground between the battered highlands. Break up the outer edge of the western block. Keep the eastern blade narrow. Let the dark floor continue on both sides of the wedge. Keep the limb sharp and the rock matte, with no visible haze, frost, liquid or glow.

## What Webb could measure

The [system model](../../../custom-kernels/trappist-1/README.md) uses a radius of 5,026 km from [Agol et al. (2021)](https://doi.org/10.3847/PSJ/abd022). It assumes zero tilt and one turn per orbit, about 4.05 Earth days.

[Piaulet-Ghorayeb et al. (2025)](https://doi.org/10.3847/1538-4357/adf207) measured how much starlight d blocked at different wavelengths during two transits. Bright regions on the star outside the planet’s path could explain why the measurements differed between visits. After correcting for the star, the team found no clear molecular absorption. The results strongly disfavor a thick, clear hydrogen atmosphere. [A thin atmosphere, high clouds and bare rock](https://science.nasa.gov/missions/webb/webb-narrows-atmospheric-possibilities-for-earth-sized-exoplanet-trappist-1-d/) remain possible. We chose a dry, airless surface. The measurements leave its colors and geography unresolved.

## From the globe to the ground

![Approved regional illustrations in the left column and Cycles views on the right. From top to bottom, the broken rim, the low pass and the northern crater.](study.jpg)

The four approved PNGs are original AI-generated illustrations. [C4b](approved/C4b-bronze.png) sets the geography, palette and proportions. The three independent regional views disagree in places about perspective, lighting and small impacts. None of the images supplies pixels to the terrain or material generator.

1. **[R4 · The broken rim](approved/R4-sunken-rim.png)** sets the shape of the wedge. In this imagined history, faults lowered parts of an old cratered plateau. A tilted block about 520 km long survived between two depressions. Its old crater lost much of its western wall. Successive lava flows buried the lower ledges and passed through the breach.
2. **[O2 · Low pass](approved/O2-low-pass.png)** sets the line of approach from the south-southwest. Fly past two detached remnants toward the broken wall. Where the perspective drawing disagrees with R4, keep the overhead geography. The render at 210 km altitude puts both remnants in view.
3. **[N1 · The northern crater](approved/N1-bronze.png)** guides the terraced wall and central rise of a younger impact about 160 km across. It excavated warmer-colored rock. Keep the fragments mostly west of the crater with a thin trail to the southwest. C4b sets how much bronze shows from afar.

The [115 editable paths](../../../tools/planet-art/trappist-1d/geography.hpp) place the highlands, faults and deposits on the sphere. The [terrain generator](../../../tools/planet-art/trappist-1d/terrain.cpp) compares the height of the old ground with the local lava level to determine which ledges remain exposed. [Impacts](../../../tools/planet-art/trappist-1d/impacts.hpp) cut across both older rock and younger plains. On the far side, a separate southern depression and irregular remnants of older rims interrupt the dark ground. Keep that hemisphere free of a second cleft.

## Photographs behind the studies

- At globe scale, follow the narrow neck of bright ground between dark plains in [Galileo’s Moon composite](https://science.nasa.gov/photojournal/moon-color-composite/) (NASA/JPL). At the much smaller scale of [Mare Moscoviense](https://science.nasa.gov/photojournal/mare-moscoviense-constellation-site/) (NASA/GSFC/Arizona State University), small craters interrupt the boundary itself.
- For the turn, trace the tapering troughs at [Tempe Fossae on Mars](https://science.nasa.gov/photojournal/pj-tempe-fossae-2/) (NASA/JPL-Caltech/Arizona State University). For the broken rim, see how cratered ground disappears in stages beneath [Mercury’s volcanic plains](https://science.nasa.gov/photojournal/volcanic-plains/) (NASA/Johns Hopkins University Applied Physics Laboratory/Carnegie Institution of Washington). The Mercury mosaic uses false color.
- The [aerial view of Mauna Loa](https://www.usgs.gov/media/images/lava-flow-mauna-loa-november-28-2022-1) shows the ragged edge of a plateau at a much smaller scale. Snow helps outline that edge on Earth. The USGS Hawaiian Volcano Observatory caption credits J. Schmith. The photographer field lists Kendra J. Lynn.
- [Dawn’s view of a fresh crater on Vesta](https://science.nasa.gov/photojournal/fresh-crater-with-dark-and-bright-material/) (NASA/JPL-Caltech/UCLA/MPS/DLR/IDA) shows bright and dark material in the same wall. Follow the separate exposures down the slope when judging the bronze fragments.

## What changed under inspection

In the first pass the wedge looked like a cutout. By pass 03 the two remnants had merged into one mound. Separating them revealed a second problem. The old rim looked like a complete circle. Pass 05 lowered its western sector and buried faint rings across the plain, but nearly lost the smaller remnant. Pass 06 restored it and raised the surviving arc. The final model keeps a brighter wedge than R4 and a more abrupt succession of southern steps than C4b.

The 16K globe samples about 1.93 km at the equator. Four 4K surveys sample the same terrain more closely. The wedge and northern crater each get a 1,600 km field at about 391 m per sample near center. Inside the wedge survey, separate 360 km and 300 km fields resolve the broken rim and the two remnants at about 88 m and 73 m. Look for a change in detail where each survey blends into the surrounding terrain, especially east of the wedge.

## Reviewing a rebuild

- Match the globe at 44° phase from 4.3 radii with a 91% disk. Cycles uses a star 2.853° across and 3.2× vertical relief. Check the same camera at physical height. The extra side-lit pass moves the light 25° east and increases exposure by 0.24 stops to reveal the ledges.
- The [scene](../../../src/scenes/trappist1.ts) rotates the atlas 43.876° east to bring its 90°W reference meridian to the 46.124°W focus. Check the warm light with tint `#c6e2ff` and normal scale 1.6. The bend survives on the initial small textures. The fragments resolve as the full material arrives.
- The three 4K maps total 14.23 MB. The 6K alternative passed the app test at 32.35 MB. The 8K maps worked in a direct preview, but both JPEGs exceeded the [startup generator’s](../../../scripts/planet-mips.mjs) decoder budget. Use the local Blender surveys for close inspection.
- A fresh build on the same host reproduced all 87 map and export files byte for byte. Reopening the packed Blender scene reproduced every 16-bit RGB sample of the 2,880 px matched frame. See the [build guide](../../../tools/planet-art/trappist-1d/README.md) for the repeatable checks.
