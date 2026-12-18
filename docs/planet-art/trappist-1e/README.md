# TRAPPIST-1 e · The Breakwater

[Approved globe](approved/W9.png) · [Orrery scene](../../trappist-1e.png) · [Rebuild and edit](../../../tools/planet-art/trappist-1e/README.md) · [All seven briefs](../trappist-1.md)

![W9, the approved illustration at left, beside the production globe rendered in Cycles. The headland points east into a dark gap beneath a bright bank of clouds.](benchmark.jpg)

## What to preserve

Follow the line of black islands down the edge of the ice. The last one juts past the point of a triangular peninsula. Across a thread of high cloud, two more islands stand in open water. Keep the dark gulf below them wide enough to see the broken northern shore of a second continent.

The **Ocean Oasis** brief led to three studies. **The Stranded Seas** explored a drier world. **The Breakwater** gave the ocean a distinctive shore. **The White Wing** supplied the sweep of cloud. Combining the last two produced a deep, rounded bank in W4, but some of the ridge disappeared. In the approved **W9 · Through the strait**, the thickest cloud stands farther east. Only its thin tail crosses the strait.

Frame the planet against black with north up and light from the right. Give the exposed rock a charcoal brown cast. Separate the cool gray of the shelf from the warmer sunlit cloud tops. Keep the deep water close to black. Even in grayscale at 150 pixels, the pale cape and the cloud bank should nearly meet above a broad dark opening.

![Matched Cycles renders of b, c, d and e from left to right, with 150 pixel disks. The upper row shows 52° phase and the lower row shows quarter phase.](gray.png)

## The observations and the imagined ocean

The [system model](../../../custom-kernels/trappist-1/README.md) uses a radius of 5,868 km from [Agol et al. (2021)](https://doi.org/10.3847/PSJ/abd022). Orrery assumes zero tilt and one turn per orbit, about 6.10 Earth days.

[Espinoza et al. (2025)](https://doi.org/10.3847/2041-8213/adf42e) observed four transits with Webb. Variations across the face of the star complicate the search for planetary absorption. Their analysis disfavors atmospheres dominated by hydrogen. [Glidden et al. (2025)](https://doi.org/10.3847/2041-8213/adf62e) found that both a bare surface and some nitrogen-rich atmospheres fit those same data. The measurements leave the sea, ice and weather in this picture entirely speculative.

For this illustration, assume some water survived the star’s bright youth. A roughly one-bar, nitrogen-rich atmosphere, greenhouse warming and heat carried by the ocean keep part of the dayside open. Liquid covers 28.2% of this model’s surface. That number comes from measuring the invented coastline.

## From the strait to the floes

![Top row, the same 2,050 km strait in Cycles at left and Orrery’s real-time renderer at right. Bottom row, Cycles views across the island gap and down into the narrow channel where three unequal floes collect.](study.jpg)

The six approved references are original AI-generated illustrations. The seventh, [Q9](approved/Q9.png), checks visibility at quarter phase. [Spherical controls](../../../tools/planet-art/trappist-1e/controls.py) turn selected landmarks into directions on the globe. Neither the terrain nor the weather generator reads pixels from these images.

1. **[W9](approved/W9.png)** governs the large shapes, light and color. **[Clear](approved/Clear.png)** shows how the sea extends beneath the cloud without the bright reflection. Keep the offshore floe, dark inlet and fork in the southern coastline from W9.
2. **[R3 · The divided shelf](approved/R3.png)** sets the local geography. Ice advancing from the dark side catches on a line of volcanic shields. A current turns past the last shield and undercuts the shelf. Follow the resulting dark cut from the pool at left between the two banks of rock. South of the point, two snowy summits share the forked western island. The eastern island carries a single cap.
3. **[H3 · The weather](approved/H3.png)** looks down on the same water. Separate the high filament from the small low clouds and leave a dark strip on either side. Preserve R3’s shoreline where the drawings disagree.
4. **[O2 · Over the islands](approved/O2.png)** looks north across the gap. The drawing shortens the crossing. At 185 km altitude with a 71° horizontal field of view, both islands and the distant ice front fit in the rendered frame.
5. **[S2 · Three floes](approved/S2.png)** guides a 385 km view of the narrow cut in R3. Rock interrupts both banks. Ice fractures around the northern outcrops. Three pieces collect in the lee, with a few smaller fragments farther downstream.

On the far side, a buried rift divides an old plateau. Long seams in the ice and a few exposed scarps give away the underlying relief. Inspect it under reversed light. The opposite shore of the dayside ocean has a separate gulf and a shorter, partly drowned ridge.

## Seeing the water through the clouds

![Cycles checks from left to right. Clear air over ground with reflection suppressed, low clouds with visible reflection, high clouds obscuring the reflection, and both decks at quarter phase.](layers.jpg)

In the first panel the coast alone describes the sea. The second shows where the star reflects from the water. In the third the high bank intercepts the light. The last panel moves the camera west while the weather stays fixed to the rotating body.

The [cloud fields](../../../tools/planet-art/trappist-1e/weather/guides.hpp) describe a single moment. The low deck spans 0.5–4 km and the high one 5–15 km. Over the strait the high filament sits about 7 km up. The [shader](../../../src/scene/wet.glsl) checks each layer on the path from the star to the water and again from the water to the eye. The reflection requires liquid. Watch it move along the edge of the ice as the phase changes.

## Earth photographs behind the studies

- In [Galileo’s Pacific composite](https://science.nasa.gov/photojournal/earth-pacific-ocean/) (NASA/JPL), cloud almost conceals the ocean reflection. The long unbroken reach of dark blue still reads as water.
- In [the view over Africa](https://science.nasa.gov/earth/earth-observatory/cumulonimbus-cloud-over-africa-8542/) (NASA/JSC, ISS Expedition 16), individual towers rise above a smoother canopy. Use the shadows on lower layers to judge their separation.
- Compare the two banks of the channel in [this 36 × 48 km view off East Antarctica](https://science.nasa.gov/earth/earth-observatory/sea-ice-and-icebergs-off-east-antarctica-76197/) (NASA Earth Observatory, Jesse Allen and Robert Simmon, EO-1 team). Fine cracks and overlapping plates interrupt stretches of quiet ice.
- In [the Islands of the Four Mountains](https://science.nasa.gov/earth/earth-observatory/islands-of-the-four-mountains-82588/) (NASA/JSC, ISS Expedition 38), cloud hides the saddles between volcanic summits. Those individual cones are much smaller than the shields in this illustration.

## Reviewing a rebuild

The approved PNGs keep their original framing. For the side-by-side plate, center W9 on (596.345, 626.958) in its 1,254 px square and scale the measured 1,198.4 px diameter to match the render. For the overhead study, locate a 258 × 172 px window in W9 starting at (554, 655). In R3 the smaller study S2 starts at (338, 225) and spans 291 × 194 px. All coordinates use the upper left as origin. The camera in the perspective sketch O2 is approximate.

- Match the globe at 52° phase from 4.3 radii, with the disk filling 91% of the frame height. At the initial time the star is 2.159° across at 0.483°E. The equatorial observer is at 51.517°W. For quarter phase move to 89.517°W. The [scene](../../../src/scenes/trappist1.ts) uses the body’s longitudes directly. The ordinary focus camera leaves more room around the disk.
- Compare the neutral Cycles light against the warm stellar light with white tint, then the scene’s linear RGB gains of (1, 1.54, 2.32). The latter compensate for much of the red cast. Judge the color across the lit ice as well as in the brightest cloud.
- The 16K ground master samples 2.25 km at the equator. Four 4K surveys cover the strait, southern shore, island summits and narrow cut. The finest resolves about 135 m per sample at center. Compare physical heights with the Cycles display’s 1.72× exposed land height and 3.15× rock slope shading. Floating ice keeps its physical height.
- Early passes produced steep coastal walls. Lowering the whole slope almost erased the western snowcap. The final pass keeps a gentle foot and steepens the upper slope inland. Check all three snow patches from above and the channel between the islands on approach.
- The [map loader](../../../src/scene/wetMaps.ts) starts with eight 512 × 256 previews. At focus, eight global maps at mixed 4K and 2K widths replace them together. On approach, six 2K square maps for the strait load at full resolution as a separate group. Check that the water stays inside the same coastline at each transition.
- The production review measured 13.60 MB of transfer for e including startup, with about 431 MB of RGBA8 textures if all groups and mip levels are resident. On a very low pass the [real-time sphere](../../../src/scene/WetBody.ts) lacks the displaced skyline and the two cloud surfaces flatten toward the horizon. Use the nested Cycles surveys to inspect the smallest floes.
