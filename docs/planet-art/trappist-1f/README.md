# TRAPPIST-1 f · The Offset

[Approved globe](approved/O2c.png) · [Orrery scene](../../trappist-1f.png) · [Rebuild and edit](../../../tools/planet-art/trappist-1f/README.md) · [All seven briefs](../trappist-1.md)

![The approved O2c globe, a matched Cycles render and the Orrery preview from left to right. One dark band climbs sharply past a white crescent in the middle of a pale ice sheet.](benchmark.jpg)

## What to preserve

Follow the dark band from the left limb. A long pale sliver lies trapped in it. Near the center the band turns north, passes a cluster of dark islands and swings east again. Keep both bends visible in full light. On the west bank of the step, two broad plates sit in a crescent of crushed ice. The larger plate lies northeast of the smaller one. Fragments dwindle toward both ends of the crescent.

The **Frozen Ocean** brief led to three studies. **The Offset** supplied the step, **The Raft** the crushed white ice, and **The Confluence** the quiet plains. Breaking every plate into small pieces made the middle look too uniform. Keeping two intact gives the eye something to find on approach. At 150 pixels the plates should merge into a single pale accent.

![Matched Cycles views of b through f at 52° phase with each disk 150 pixels across. The step identifies f on the right.](gray.png)

## What the observations allow

[Agol et al. (2021)](https://doi.org/10.3847/PSJ/abd022) used transits and their timing to constrain the planets’ sizes and masses. Several mixtures of rock, iron and lighter material could explain f’s density. The [system model](../../../custom-kernels/trappist-1/README.md) adopts a radius of 6,664 km and assumes zero tilt and one turn per orbit, about 9.21 Earth days.

[Lim et al. (2026)](https://doi.org/10.3847/1538-3881/ae990a) observed five transits with Webb. Even the visits least affected by stellar flares place tight limits on the hydrogen and helium atmospheres they tested. Heavier atmospheres remain possible. The spectra leave the surface unresolved.

For this illustration, imagine enough water to fill broad basins and a climate cold enough for even the dayside ocean to freeze. A few summits reach through the ice on a shallow shelf. An ocean hundreds of kilometers deep would make those islands difficult to explain. The amount of water, ice cover, colors and fracture history are all speculative.

## Reading the break at three scales

The approved PNGs are original studies made with OpenAI image generation. The [terrain controls](../../../tools/planet-art/trappist-1f/controls.py) use hand-placed landmarks and a perspective camera. The generator builds the surface without sampling the illustrations.

**[O2c · Globe](approved/O2c.png)** sets placement and color. At the comparison camera, one central pixel on a 150-pixel disk spans about 70 km. The dark stripe represents many openings filled by successive generations of smoother, darker ice. Each white plate represents a province of welded ice hundreds of kilometers across.

![The regional drawing R1 at left and a Cycles view about 4,650 km across at right. The two plates sit opposite dark islands.](central-step.jpg)

**[R1 · Central step](approved/R1.png)** guides the broken margins. Trace the paired old ridges from the left. They end against the crescent and resume farther south on the other bank. The length of the step alone cannot tell us how far the ice moved. Look for a younger hairline crack crossing the smaller plate and continuing over the refrozen band. R1 changes the islands and adds streaks across the plains. Follow O2c where the outlines differ.

![The L1 study at left and the modeled ridge in grazing light at right. Tilted plates cast long shadows over smooth ice. A younger fracture cuts across the pile.](ridge.jpg)

**[L1 · Pressure ridge](approved/L1.png)** guides local relief. Thin sheets ride over one another. A line of white splinters marks where gray ice grew around the rubble. The drawing leaves a gap between two traces of the youngest break. The separate Cycles model carries that split through the pile. Its view spans about 182 m at center, with the highest crest 4.71 m above the local datum. This is an illustrative site with no fixed location on the globe. Only the collective roughness of such ridges matters from orbit.

## Visual references and credits

- In [Galileo’s Europa mosaic](https://www.jpl.nasa.gov/images/pia01644-san-andreas-sized-strike-slip-fault-on-europa/) (NASA/JPL/University of Arizona), displaced features across a fault reveal lateral motion. The paired ridges on f borrow this visual cue. The forces and scale on f are unknown.
- A crop of [sea ice off East Antarctica](https://science.nasa.gov/earth/earth-observatory/sea-ice-and-icebergs-off-east-antarctica-76197/) guided the contrast between younger and older ice in the first globe studies and R1. Credit NASA Earth Observatory, Jesse Allen and Robert Simmon, using ALI data from the NASA EO-1 team.
- [Arctic aerial frame 06318](https://science.nasa.gov/earth/earth-observatory/flying-over-arctic-sea-ice-49932/) guided the appearance of broken sheets in L1. Credit NASA Digital Mapping System team and Operation IceBridge Arctic 2011. [Duncan et al. (2018)](https://doi.org/10.1017/aog.2018.2) measured young Arctic pressure ridges with maximum exposed heights of 2.1–4.8 m in their sample. This gives the model a scale to explore. Ice thickness and behavior on f remain unknown.

The Antarctic and Arctic photographs served as inputs to R1 and L1 respectively. Orrery distributes the studies and renders without the source photos. See the [project credits](../../../CREDITS.md), [NASA media guidance](https://www.nasa.gov/nasa-brand-center/images-and-media/) and [JPL image use policy](https://www.jpl.nasa.gov/jpl-image-use-policy/) for reuse.

## Reviewing a rebuild

![Cycles views from left to right at quarter phase, in full light, under reversed illumination and on the far side. An older arc forks around a quiet plate on the reverse hemisphere.](relight.jpg)

1. Match the globe at 52° phase from 4.3 radii, north up, with the disk filling 91% of the frame height. The star starts at 0.145916° W. Place the observer on the equator at 52.145916° W. To align O2c, center the 1,254 px original on (588.142, 631.651) from the top left and match its measured diameter of 1,205.744 px.
2. Move the observer to 90.145916° W for quarter phase. Then restore the original camera and move the light for the full and reversed lighting tests. Under diagnostic light on the far side, look for two older arcs enclosing smooth ice and a renewed tear on one flank.
3. Check the 12,288-pixel global map and both local surveys in Cycles. The finer survey resolves about 195 m per sample at center. Keep the main render at physical relief. Inspect the transitions under light from both sides.
4. Compare the [scene](../../../src/scenes/trappist1.ts) under white tint and the selected `#badbff` tint. The warm star leaves a slight rose sheen on the newly frozen ice. Twilight looks bluer than in the neutral render. Check the dark step in the 512 × 256 startup maps and the islands after the full maps arrive.

The browser uses 4K color and 2K normal and roughness maps. Including previews, the review measured 2.18 MB of transfer and estimated 66 MiB for RGBA8 textures and mipmaps. The shared loader requested all three full maps while b still had focus. On very close approach, the narrow crossing softens. Use the Cycles surveys for that detail.
