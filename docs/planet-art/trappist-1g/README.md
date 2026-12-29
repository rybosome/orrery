# TRAPPIST-1 g · The Comb

[Approved globe](approved/C3b.png) · [Orrery scene](../../trappist-1g.png) · [Rebuild and edit](../../../tools/planet-art/trappist-1g/README.md) · [All seven briefs](../trappist-1.md)

![From left to right, the approved C3b globe, the Cycles render and the Orrery material preview. A dark mountain belt branches across pale ice. The longest spur curls back on itself.](benchmark.jpg)

## What to preserve

Follow the dark divide from the upper left toward the lower right. Keep the backbone connected and the upper snowfield quiet. A narrow strip of pale ice rounds the hook on the middle spur. Below it, the last two groups of summits dwindle beside a short, smoke-blue fan of ice.

The **Glacial Giant** brief led to three studies. **The Comb** supplied the hook, **The Fork** the diminishing summits and **The Amphitheatre** the spreading ice. Ending the fan halfway across the lower plain leaves room for snow all the way to the limb.

![Grayscale disks of TRAPPIST-1 b through g, each 150 pixels across. At right, the dark branching divide on g stands out beside the single stepped seam on f.](gray.png)

At this camera distance, a pixel at the center of a 150-pixel disk spans about 76 km. The hook represents a whole mountain province. A 3 km ridge near disk center would cast only about 4 km of shadow on level ice. The charcoal-brown color of the rock keeps the divide visible even in full light.

## Could the peaks stand clear?

[Transit observations](https://doi.org/10.3847/PSJ/abd022) give g an estimated radius of 7,204 km and a mass of 1.321 Earths. It receives about a quarter as much starlight as Earth. [Models of its interior](https://doi.org/10.1051/0004-6361/202450307) can fit that radius with a dry planet or with a larger iron core and 3.8% water by mass. A deep global ocean could drown the entire range.

For this landscape, imagine a much smaller supply of water. Snow collects in sheltered basins while steep slopes shed their cover. Glaciers widen the passes and overtop the lower ridges. The water, climate and geography are inventions. [Orrery’s spin model](../../../custom-kernels/trappist-1/README.md) assumes zero tilt and one rotation every 12.35 days, synchronous on average.

## Where the glaciers meet

The three approved studies were made with OpenAI image generation. **[C3b · Globe](approved/C3b.png)** sets placement, spacing and color. We [traced the outlines](../../../tools/planet-art/trappist-1g/trace.cjs) of exposed rock and snow pockets on C3b. The generator projects the contours onto the sphere and computes new elevations, unlit colors and slopes.

![R1, Cycles and the Orrery preview. Two broad streams meet below the hook, run side by side and widen into the plain.](confluence.jpg)

**[R1 · Confluence](approved/R1.png)** interprets a 420 × 280 pixel window starting at (233, 661) in C3b, about 4,800 km across the middle. R1 cuts deeper inlets into the rock and adds fine streaks. Follow the faint debris line until it disappears under fresh snow. Use C3b where the outcrops or the edge of the fan differ.

The lower spur turns the eastern stream along its north face. Beyond the last summits the ice runs over the buried ridge at 718 m above the reference sphere. Ice thickness there is unknown. All twelve routes descend along the modeled surface at 9,823 sample points roughly 5 km apart. This checks the slopes along the chosen paths. Glacier speeds and mass balance remain unknown.

![The L1 study and a Cycles model of the last shoulder in grazing light. A broken line of rocks casts shadows onto smoother ice.](margin.jpg)

**[L1 · Rock and ice](approved/L1.png)** guides a separate [32 km terrain study](../../../tools/planet-art/trappist-1g/margin/README.md) with no fixed location on the globe. The modeled shoulder is blockier and the snow chute narrower. The highest crest reaches 1.705 km above the local datum. With the star just 6.84° above the horizon, even small knobs cast long shadows across the ice.

## Visual references and credits

- In Greenland’s [Watkins Range](https://science.nasa.gov/earth/earth-observatory/shedding-light-on-greenland-147530/), ice follows a pointed spur and bends around its tip. Credit Joshua Stevens, NASA Earth Observatory, using USGS Landsat 8 data.
- Alaska’s [Malaspina Glacier](https://science.nasa.gov/earth/earth-observatory/malaspina-glacier-alaska-86767/) spreads out as it clears the last rock shoulders. Credit Jesse Allen, NASA Earth Observatory, using USGS Landsat 8 data.

We studied these photographs separately. The artwork and textures contain no Earth imagery.

## Reviewing a rebuild

![Cycles views in full light, with the light reversed, at grazing incidence and on the far side under diagnostic light. A separate arc cups the far basin.](relight.jpg)

1. [Match the globe](../../planet-preview.md#inspect-the-comb) at 52° phase, north up, from 4.3 radii. Place the observer at 50.91032°W with the star at 1.08968°E. In the 1,254 px original, the disk measures 1,136.806 px across and centers on (626.738, 631.062) from the upper left.
2. Reverse the light. The hook should stay dark as the shadows change sides. On the far hemisphere, look for a separate arc and the broken line of a lower ridge south of the basin.
3. Check the two finer surveys in Cycles over the 12,288 × 6,144 global map. The hook survey resolves 264 m per sample at center. Inspect its northern edge under light from both sides, where the overlap crosses steep terrain.
4. Check the [scene](../../../src/scenes/trappist1.ts) with tint `#c6e5ff` and normal strength 2. The ice stays cool under the warm star. The shaded hook appears darker than in C3b. Follow it from the 512 × 256 startup previews through the full maps.

The browser uses 4K color and 2K normal and roughness maps. Including previews, the production review measured 3.16 MB of transfer and estimated 66 MiB of texture memory with mipmaps. The loader requested the full maps while b still had focus. On close approach the narrow margins soften. Use the Cycles surveys for those details.
