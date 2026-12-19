# The Window

[Evidence and approved brief](../kepler-47.md#b) · [Four approved originals and prompts](approved/record.json) · [Arrival and daylight links](../../../custom-kernels/kepler-47/README.md) · [Source and rebuild](../../../tools/planet-art/kepler-47b/README.md)

![K1, neutral Cycles and the shipping viewer at the same phase and disk size](benchmark.jpg)

One dark opening runs from a thin western tail into a broad eastern head. Even at 150 pixels, the pale border surrounds the head. [K1](approved/K1.png) sets that placement. [W1](approved/W1.png) sets the round bank opposite the comb and leaves a dark lane beyond the longest thread. The globe comparison holds distance at 4.3 radii and phase at 48°, north up, with a 378-pixel disk in each panel. Only the viewer has the normal star field and postprocessing.

![H1 and L2 with overhead and low views of the same filament in Cycles and the viewer](crossing.jpg)

[H1](approved/H1.png) sets the crossing currents. The original 8K globe alone blurred their intersection. The final model samples a small region about 5.6 times more finely in Cycles. The lower rows break up in places and the upper strands are thicker than in H1. [L2](approved/L2.png) governs the shadow in the low view. At 50 km separation the shadow still follows the bright knot. Tripling the separation detached the shadow and darkened the far bank. This gap is an illustration parameter. Neither the cloud height nor the winds have been measured.

The lower row compares the same motif under different illumination. Cycles uses an artificial low key from the northwest, with +1.1 EV. Orrery looks north from 12° south under the actual daylight key. Its grazing view is higher to keep the foreground clear of the near plane. Two diffuse shells and a thin coverage field give less luminous edges than the paintings. The single-mesh browser approximation softens the finest shadows and has no volumetric scattering.

## Orientation and light

At 2011-05-13 00:00 UTC (ET 358516866.2), A spans 1.658° and B sits 6.745° away in b’s sky. A supplies the warm scene light (#fff1db, intensity 2.5), with 0.12 ambient fill. Both stars retain their emission. Arrival shows the back of the planet. The camera faces a 141.21° crescent at 1440 × 900 and 156.66° at 390 × 844. Moving to the same instant in daylight shows the opening without altering that first view.

The illustration uses orbital north, a prograde 16-hour period and a zero meridian facing the projected 48° daylight eye at the epoch. Local +Y points east. [CloudVeil](../../../src/scene/CloudVeil.ts) computes an absolute rotation from ET every update. The kernel and its coordinates are unchanged. Both paths to A use the scene’s existing positions. The standard material gets its point light from the scene. The lower deck’s shadow uses the body-to-A direction provided by the runtime for each body, independent of focus.

A gray standard material responded to a white versus warm lamp with center RGB (164,164,164) and (164,156,141). Adding a rim left the center unchanged. The existing giant shader gave (120,121,121) for both lamps. The opt-in [cloud calculation](../../../src/scene/cloudVeil.glsl) changes diffuse color on b only. It follows the eye down to the lower shell and traces toward A to sample the upper coverage again. The standard scene illumination, overlay, bloom and tone mapping remain active.

## Sampling and transfer

| Check                                                             | Approximate km per pixel |
| ----------------------------------------------------------------- | -----------------------: |
| 150 px disk, diameter average                                     |                      259 |
| Desktop arrival / daylight, subobserver point                     |                  70 / 42 |
| Phone arrival / daylight, subobserver point                       |                190 / 115 |
| Neutral Cycles globe / quarter, reverse, far side, seam and poles |                  53 / 43 |
| Cycles whole opening / approach / crossing                        |        17.4 / 25.7 / 5.3 |
| Viewer approach / crossing                                        |               18.6 / 4.0 |
| Global master / survey master, equator                            |             14.92 / 2.65 |
| Startup / global / local survey in Orrery, equator                |        239 / 59.7 / 5.31 |

Near the horizon the footprint stretches along the line of sight. Review the strand and its displaced shadow there. Distant rows appear compressed.

| Files                               | Transfer bytes | RGBA8 decoded | With GPU mips |
| ----------------------------------- | -------------: | ------------: | ------------: |
| 512 × 256 pair from Vite            |        467,116 |         1 MiB |      1.33 MiB |
| 2048 × 1024 color and optics        |      2,985,161 |        16 MiB |     21.33 MiB |
| 2048 × 1024 survey                  |      2,576,728 |         8 MiB |     10.67 MiB |
| Alternative 4096 × 2048 global pair |     10,384,480 |        64 MiB |     85.33 MiB |

Sizes are file bytes before headers. The first three rows together use 25 MiB decoded, about 33.33 MiB of texture storage with mip chains. Browser copies and temporary allocations are extra. In a matched 2K versus 4K Vite build, mean absolute RGB differences in the central daylight disk were 0.27 levels out of 255, rising to 0.52 on approach. Some fine pixels differed by 24 levels. The smaller global pair retains the silhouette while the separate survey sharpens the crossing.

The startup pair stays resident. Detail starts after sustained focus at 100 px, or 320 px without focus. Close focus loads the survey at 1,152 px and releases it below 864 px. The low-memory path skips it. A delayed sibling leaves the previous complete pair in place. A failed initial pair leaves the original teal fallback. A failed survey retains the medium globe.

## Checks

- Two independent builds matched byte for byte across both raw fields, four lossless masters, both candidate pairs and the survey. The packed blend reopened from another directory in a new Blender 5.3.1 process. Neutral, desktop daylight, crossing and both raking views matched every decoded channel.
- The mean change across ±180° stayed under 1.64 levels in every channel. The range around the first and last texel rows was at most 8. Mean differences at corresponding samples in all four survey blend strips were under 2.27 levels per channel. Check the [validation code](../../../tools/planet-art/kepler-47b/verify.py) for coordinates and tolerances.
- [Production Playwright captures](../../../tools/planet-art/kepler-47b/capture.mjs) use the actual route without app test switches. Review the day and arrival cameras, saved-link reloads, focus on B and back to b, forward and reverse playback, the four survey edges, and interrupted loads. The tests also check the close-detail threshold, low-memory behavior and handle release.
