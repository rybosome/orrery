# Uranus in northern spring

[Approved benchmark](benchmark/) · [Rebuild v02](../../../tools/planet-art/uranus/README.md) · [Blender studio and cameras](../../../tools/planet-art/uranus/studio/README.md) · [Sources](../../../CREDITS.md)

![Uranus in the material preview with the pale northern haze and fine rings at normal exposure](system.png)

In Sol, choose **Controls → Guides → Focus → Uranus**. The starting view faces the quieter southern hemisphere. Set the clock to 10 November 2022 around 11:10 UTC and refocus to see the sunlit north. Open **Help → Sources & credits → Uranus** for the observations and assumptions. [The browser test](../../../e2e/uranus.spec.ts) restores the northern camera directly.

## What to look for

![Approved 150-pixel globe with the pale northern haze](benchmark/north150.png)

The small disk should show the pale haze even when the two clouds disappear. The approved C22b benchmark sets the following comparisons for the finished v02 material. View these original illustrations at native resolution.

| View                                                                                  | Decision                                                                                                                                                                                                              |
| ------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Near opposition](benchmark/epoch.png) and [40° phase](benchmark/north.png)           | Keep the broad blue-green field and pearl-colored north. The viewing angle changes the apparent contrast.                                                                                                             |
| [Boundary](benchmark/brow.png)                                                        | A shallow undulation around 45° N separates the haze from the clearer air. A narrow lighter collar follows it near 48° N. C22b increases contrast on either side while leaving the center of the transition in place. |
| [164° E, 41.5° N](benchmark/cloud164.png) and [188° E, 34° N](benchmark/cloud188.png) | The lower wisp is brighter. The two lie on opposite sides of the texture seam.                                                                                                                                        |
| [Bright limb](benchmark/limb.png) and [terminator](benchmark/dusk.png)                | Fine detail fades along a longer path through the haze. The lit edge stays colored.                                                                                                                                   |
| [South](benchmark/south.png)                                                          | Most of the weather below 30° S is inferred. Keep it quiet.                                                                                                                                                           |
| [Ring transit](benchmark/thread-crop.png)                                             | At normal exposure a thin arc against the sky darkens over the disk. Judge its width at one image pixel per display pixel.                                                                                            |

## Observations and reconstruction

The [Hubble OPAL Cycle 30 maps](https://archive.stsci.edu/hlsp/opal/opal-uranus-cycle-30) cover two rotations on 9–10 November 2022. Rotation B supplies the haze boundary and two cloud sites. Local red contrast in F657N was roughly 4.4% and 7.6%, with less than 1% excess in the two shorter visible bands. F845M helps locate structure. The inferred wisps, gradients, local contrast and fine streaks reflect the limits of a disk about 95 detector pixels across. The [field generator](../../../tools/planet-art/uranus/fields.cpp) draws all three delivered channels procedurally.

Visible color follows [Irwin et al. (2024), Fig. 7](https://doi.org/10.1093/mnras/stad3761). The [material](../../../src/scene/uranus.glsl) starts at relative linear RGB (0.618, 0.874, 1.000). It evaluates slant attenuation and illumination at draw time. The empirical phase response preserves the shared exposure. At extreme phase the crescent becomes very dark. There is no separate forward-scattering shell.

The weather stays fixed in IAU_URANUS at every date. North is +Z even with retrograde spin. Longitudes increase from +X toward +Y. Cloud coordinates use planetographic latitude on the 25,559 × 24,973 km figure. The camera and Sun use planetocentric latitude. SPICE moves the body and changes the illumination. A 1986 view therefore shows southern summer lighting on the same 2022 atmosphere. A seasonal interpolation would require independent constraints on weather development.

The [PDS ring table](https://pds-rings.seti.org/uranus/uranus_rings_table.html) underlies the existing [coverage profile](../../../scripts/ring-coverage.mjs). The ten components share one equatorial plane. Circular averaging omits Epsilon’s eccentricity, variation in width and azimuthal structure. The sheet casts no mutual shadows with the globe. Subpixel arcs can disappear near a plane crossing.

## Checks and cost

Run the [matched camera checks](../../../tools/planet-art/uranus/studio/README.md) against the full material. In the reference Chromium Metal run the 95th percentile of absolute RGB differences was at most one 8-bit level in each of the ten comparisons. Motion and oblique views can expose sampling differences at silhouettes. The 2048-wide full map saves 1,928,912 bytes and 32 MiB of mipmapped storage relative to the 4096-wide trial.

| Direct view | Weather and ring files | Resident weather with mipmaps |
| ----------- | ---------------------: | ----------------------------: |
| Startup     |           28,898 bytes |                      0.17 MiB |
| Medium      |          305,125 bytes |                      2.83 MiB |
| Full        |          885,980 bytes |                     10.83 MiB |

The preview stays resident. The table counts a direct visit to each tier. Moving from medium to full also transfers the earlier map. On one M4 Pro run in Chromium Metal, median frame submission intervals stayed at 8.3 ms and close-view p95 changed from 9.5 to 10.2 ms. These measurements exclude network variability and do not predict performance on phones.

## Credit

The study used NASA/ESA Hubble Space Telescope WFC3/UVIS observations from GO 16995, PI Amy Simon, obtained from MAST at STScI, operated by AURA under NASA contract NAS 5-26555. [OPAL high-level science products](https://doi.org/10.17909/T9G593) by NASA, ESA, A. A. Simon, M. H. Wong and the OPAL team are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The illustrations use measurements from those maps. The underlying photographs remain in the archive. See [image credits](../../../CREDITS.md) for each asset and the ring source.
