# Kepler-47 d · The Bend

[Three worlds](../kepler-47.md) · [Daylight links for desktop and phone](../../../custom-kernels/kepler-47/README.md) · [Rebuild the artwork](../../../tools/planet-art/kepler-47d/README.md)

Look for the blue channel that turns south on the bright limb. Follow the shorter parallel threads inward. Their ends belong to the walls of a few large, uneven cells. At 150 pixels the bend still reads in gray. Near 14° E, 15° S the shared walls rise into warmer knots.

![Approved globe, Cycles and the normal Orrery viewer at equal disk diameter](benchmark.jpg)

## What the four pictures settle

- [D3b-3](approved/D3b-3.png) fixes the unequal lane lengths, pale rims against slate, broad quiet cap and clockwise turn. The arc separates this planet from [b’s single diagonal opening](../kepler-47b/README.md).
- [D3b-3R](approved/D3b-3R.png) keeps one long channel unbroken. On its inside, irregular loops share walls. A few openings remain incomplete.
- [D3b-3L1](approved/D3b-3L1.png) sets the shallow banks along the wind. [D3b-3L2](approved/D3b-3L2.png) reserves the thickest crowns and offset shadows for junctions.

The [approval record](approved/record.json) preserves the prompts, lineage and hashes. The globe sets the geography. The other studies guide local structure and height. They are separate illustrations with different perspectives.

![Regional and low-angle illustrations beside the two renderers](junction.jpg)

Early renders closed too much of the channel. Narrower paths and fine strands leave a strip of blue between the two bright edges. A 110 km displacement produced angular dark cuts at grazing incidence. The final model uses smoother crests rising up to 65 km above a nominal 90 km gap. Tripling only the separation shifted the shadow too far from its bank. The final low views have shallower relief and softer edges than the paintings. The browser approximates the relief on a sphere. Its foreground also softens where the view leaves the detailed region.

## What the evidence supports

[Orosz et al.](https://arxiv.org/pdf/1904.07255#page=52) find a 187.37-day orbit, a radius of 7.04 Earth radii and a low density consistent with a substantial hydrogen and helium envelope. The [system brief](../kepler-47.md) gives uncertainties and sources. We have no resolved weather map. The colors, rotation, cloud heights and the change from wind-stretched lanes to open cells are artistic choices. The whole pattern rotates rigidly. A wind field or an evolving convection model would require more assumptions.

[The Cassini Jupiter mosaic](https://science.nasa.gov/resource/high-resolution-globe-of-jupiter/) (NASA/JPL/University of Arizona) provides a check on how long bands compress at the limb. [Cassini’s view of Saturn](https://science.nasa.gov/resource/impressions-from-cassini/) (NASA/JPL/Space Science Institute) shows fine structure within sheared bands. [Terra’s view over the Pacific](https://science.nasa.gov/earth/earth-observatory/open-and-closed-cells-over-the-pacific-87456/) (Jeff Schmaltz, NASA LANCE/EOSDIS Rapid Response) suggests unequal openings and shared rims. Only the shapes inform the artwork. The scale and physics of those terrestrial clouds stay separate. These are viewing references under the [NASA and JPL guidance](../kepler-47.md#spacecraft-comparisons). All texture samples come from the procedural fields.

## Framing and light

The [viewer](../../../src/scenes/kepler47.ts) still opens at b on 13 May 2011 at 00:00 UTC. Seen from d at ET 358516866.2, the stars are 6.281° apart and A spans 0.717°. Only A lights the planet. Both stars keep their emission. The daylight focus on d stays at 45° phase. The 48° white-key station matches the study. Both have east on the right. The daylight studio uses the scene’s warm key at 2.5 and ambient level 0.12. Blender Standard and the browser’s postprocessing differ.

The [kernel pack](../../../custom-kernels/kepler-47/pack.json) gives positions. Project the daylight eye into the plane perpendicular to orbital north to set zero longitude. Compute an illustrative prograde 20-hour turn directly from elapsed ephemeris time. Reloads and a forward and backward step reproduced the same central pixels at the epoch. A focus trip to B and back changed mean RGB by less than 0.001 on a scale of 255. The default arrival and the physical radii are unchanged.

| View                    | Diameter or range      |             km per pixel |
| ----------------------- | ---------------------- | -----------------------: |
| Distant disk            | 150 px                 |      599 across diameter |
| Desktop, 1440 × 900     | 658 px                 |             96 at center |
| Narrow, 390 × 844       | 280 px                 |            274 at center |
| Approach                | 1.89 radii             |             43 at center |
| Junction                | 1.19 radii             |            9.2 at center |
| Global master / runtime | 8192 / 2048 wide       |  34.4 / 137.8 on equator |
| Inner survey / runtime  | 4096 / 2048 across 32° | 6.12 / 12.24 north–south |

The body radius is 44,901.824 km. Center samples use twice the camera altitude times the tangent of half the vertical field divided by the canvas height. Foreshortening spreads the footprint near the horizon. The [studio](../../../tools/planet-art/kepler-47d/studio.py) also checks the poles, the ±180° join, the far-side meander, quarter, crescent, reverse light, each deck in isolation and two elevations over the junction.

## Transfer and rendering cost

The old smooth material showed no lanes. The [two-deck material](../../../src/scene/cloudVeil.glsl) follows the eye to the lower sphere and traces toward A to shift the shadow. On d the survey supplies three optical fields and height gradients perturb the lit normal. Lower color remains global. In Cycles the two decks are separate meshes with real displacement and shadow rays. Neither renderer samples painted highlights or a baked night side.

| Additional files for d       | Encoded bytes | RGBA8 equivalent including mipmaps |
| ---------------------------- | ------------: | ---------------------------------: |
| Two 512 × 256 startup PNGs   |       413,462 |                           1.33 MiB |
| Chosen 2048 × 1024 pair      |     3,012,712 |                          21.33 MiB |
| Alternative 4096 × 2048 pair |    10,644,115 |                          85.33 MiB |
| Shared 2048 × 1024 survey    |     2,913,401 |                          10.67 MiB |

Actual cold Chromium transfers for the chosen pair were 3,013,312 bytes including reported overhead. At arrival only the two previews for d transferred. At normal daylight focus the complete medium pair replaced them. The survey loads on focused approach at 1152 pixels, releases below 864 and stays off under the low-memory setting. With previews retained the three levels use about 33.33 MiB, compared with 97.33 MiB for the larger alternative. These are texture estimates excluding CPU copies, other bodies, transient uploads and driver overhead.

Two production Vite builds used the same survey. Mean absolute RGB differences between candidates were 0.20 at distance, 0.82 at daylight focus, 2.19 on approach and 0.55 at the junction (central radii 70, 324, 425 and 423 pixels respectively, 8-bit channels). The 4096 pair sharpened wisps outside the inset. The improvement at the main views did not justify another 64 MiB. Failure tests left a lit slate sphere, a complete preview or the global pair depending on the missing level. Once a delayed second map arrived the desktop disk matched the original.

Two independent bakes agreed across raw fields, master images, candidates and survey. Six reopened Cycles views matched decoded pixels. All four margins agreed to within 4.83 levels of mean absolute difference per channel at corresponding sample points. The maximum channel mean across the longitude seam was 1.55 or less. Both pole rows were constant. See the [verification commands](../../../tools/planet-art/kepler-47d/README.md) for the sampling and tolerance checks.
