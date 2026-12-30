# TRAPPIST-1 h · The Missing Rim

[Approved globe](approved/M1d.png) · [Orrery scene](../../trappist-1h.png) · [Rebuild and edit](../../../tools/planet-art/trappist-1h/README.md) · [All seven briefs](../trappist-1.md)

![From left to right, the approved M1d globe, a Cycles render and the Orrery material preview. Two low outcrops overlook a dark plain. A smaller basin cuts into its eastern edge.](benchmark.jpg)

## What to preserve

Follow the two low ridges along the north. The smaller one sits to the right. Trace the faint southern arc and imagine where the two ends would meet. A younger impact tore away that part of the wall. Keep the plain quiet enough to see the gap. Leave the three silver marks on the opposite side for someone who comes closer.

![TRAPPIST-1 b through h in color and grayscale, each 150 pixels across. At far right, h has a quieter interior and a less complete circle than b at far left.](family.png)

At this scale, one pixel spans about 51 km at disk center and 68 × 53 km at the middle silver mark. The old basin stretches roughly 4,280 km across its inferred outline. We built it from linked scarps, buried most of the older craters and cut through the east with a second basin about 1,460 km across. On the far side, look for a low saddle dividing two lobes of an older depression.

## How much can we see?

[Agol and colleagues (2021)](https://doi.org/10.3847/PSJ/abd022) estimate a mass about a third of Earth’s and an orbit that gives h about 14% as much starlight per square meter. [Orrery](../../../custom-kernels/trappist-1/README.md) uses a radius of 4,817 km and assumes zero tilt and one rotation every 18.77 days. That keeps the star low over the western hollows.

[Peacock and colleagues (2026)](https://doi.org/10.3847/1538-3881/aeb943) found signs of cooler patches on the star in the first of two Webb transits of h. The second spectrum was nearly flat. An airless world, a clear atmosphere rich in nitrogen with some methane and a hazy world like Titan all fit. We chose a clear sky so the faint western marks would survive near the edge of the day side. The geography, frost and colors are inventions.

## From the globe to one hollow

The three approved studies used OpenAI image generation. The [original brief](approved/THE-MISSING-RIM.md) preserves the proposal as written before approval, including links into the separate concept archive. The three originals below are the production references.

**[M1d · Globe](approved/M1d.png)** sets the positions, tone and clear limb. We projected [121 hand-placed guides](../../../tools/planet-art/trappist-1h/controls.py) onto the sphere, including 18 outlines where frost might collect. The generator builds new relief, color and roughness without copying pixels from the illustrations. The southern sweep came out brighter than in M1d.

![R2, Cycles and Orrery. The long hollow narrows at a low crosswise ridge. Several patches of silver lie in its broad lower end.](hollows.jpg)

**[R2 · Western hollows](approved/R2.png)** develops the 114 × 76 pixel window starting at (211, 587) from the upper left of M1d. Follow the chipped right bank past the narrow waist to the empty head. The largest group of pockets lies to the southwest. In the 1,500 km Cycles survey the head is narrower. In Orrery the smallest pockets run together.

![L3 and a separate Cycles terrain study. A sunlit edge runs down a dark spur between two unequal arms of silver. A nearer lip hides part of the shorter arm.](spur.jpg)

**[L3 · Low over the frost](approved/L3.png)** guides a separate [85 km terrain study](../../../tools/planet-art/trappist-1h/local/README.md) near 84.73°W, 0.73°S. The spur reaches left from the ragged wall. The nearer lip hides about a third of the sampled short arm and leaves the long arm in view. This model exaggerates the relief, with the far wall rising up to 13.39 km above the tangent plane. The shaded silver is dimmer than in L3.

## Could the frost stay in shadow?

A wall rising 1.6 km over 10 km can screen a star about 9° above the horizon. The upper edge of the star reaches about 6.7° at the spur in our spin model. A group of small hollows gives each patch its own nearby wall.

The [horizon test](../../../tools/planet-art/trappist-1h/shadows.py) samples the finished heights every 500 m out to 88 km along seven bearings, allowing for the width and motion of the star. Of 31,654 cells at least half covered by frost in three detailed surveys, 31,640 passed. Twelve in the north and two in the south fell short. In Cycles, indirect light reveals the silver in shadow. This test covers direct light alone. Heat from the walls and ground, frost chemistry and the supply of material all affect whether frost could last.

## Visual references and credits

- [Galileo’s view of Doh within Asgard](https://science.nasa.gov/photojournal/impact-craters-on-icy-callisto-doh-crater-and-asgard/) shows younger scars across the broken rings of a 1,700 km basin on Callisto. Credit NASA/JPL/ASU.
- [The lunar north pole](https://science.nasa.gov/photojournal/the-lunar-north-pole/) shows how a narrow lit ridge can border deep shadow. Credit NASA/GSFC/Arizona State University. Identifying exposed ice took [separate spectral measurements](https://doi.org/10.1073/pnas.1802345115).
- [Cassini’s three views of Titan](https://science.nasa.gov/photojournal/cassinis-three-views-of-titan/) show how haze can hide the ground at visible wavelengths. Credit NASA/JPL/Space Science Institute.

The artwork and textures contain no spacecraft imagery.

## Reviewing a rebuild

![Cycles views of the globe in full light, at the approved phase, in grazing light and with the light reversed. The eastern cut remains visible as the shadows move.](relight.jpg)

1. [Match the globe](../../planet-preview.md#inspect-the-missing-rim) at 52° phase, north up, from 4.3 radii. Place the observer at 52.32373589°W and the star at 0.32373589°W. The original 1,254 px square has a disk 1,140.778 px across centered at (627.394, 628.197).
2. Reverse the light. Keep the northern ridges separate and the frost in place. Use [Cycles](../../../tools/planet-art/trappist-1h/blend/README.md) to check cast shadows. Orrery shades a sphere with a normal map. A few warm flecks can show past the terminator at crescent phase.
3. Check the [scene](../../../src/scenes/trappist1.ts) with tint `#cee5ff` and normal strength 1.75. Follow the western hollows from the 512 × 256 previews to 4K color and 2K normal and roughness maps. Including previews, the production review measured 5.31 MB of transfer and estimated 66 MiB of texture memory with mipmaps. The browser maps cannot resolve the separate L3 spur.
