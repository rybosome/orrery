# Neptune · the southern streamer

[Approved views](benchmark/frames/) · [Camera settings and image hashes](benchmark/V89b.json) · [Rebuild the weather and Blender studio](../../../tools/planet-art/neptune/README.md) · [Runtime maps](../../../public/static/textures/planets/neptune-1989/)

![The Great Dark Spot and its southern streamer at 40° phase in the V89b illustration, Blender Cycles and Sol](match-focus.png)

Look for a bright stroke on the 150-pixel disk. Move closer and follow the breaks in the line along the dark storm’s southern edge. A small white cloud sits on its own below. Half a rotation later, look for a much shorter streak and a fleck above the faint southern oval. Most of this side stays quiet.

| [Storm portrait](benchmark/frames/focus.png)          | [Quiet hemisphere](benchmark/frames/focus-away.png)             |
| ----------------------------------------------------- | --------------------------------------------------------------- |
| ![V89b storm at 150 pixels](benchmark/frames/far.png) | ![V89b quiet side at 150 pixels](benchmark/frames/far-away.png) |

The **V89b** visual benchmark and finished **v01** artwork received separate approvals on 28 December 2026. The [four original PNGs](benchmark/frames/) preserve the focus views and their distant counterparts. The camera record retains its historical submission status and hashes for all 48 studies. The plates show reduced views. See [the Sol capture](sol.png) at native resolution.

## One day of weather

![The short high cloud, small fleck and southern oval in the illustration, Cycles and Sol](match-focus-away.png)

Voyager 2 observed both weather systems on **14 August 1989**. In the [early exposures](https://pds-rings.seti.org/holdings/volumes/VGISS_8xxx/VGISS_8206/DATA/C11058XX/), clear frame C1105832 at 02:31:58 UTC sets the Great Dark Spot’s broad western shoulder, upper break and long southern streamer. Orange frame C1105844 confirms the detached knot. The two smaller brightenings on the quieter side recur in [clear, green and orange frames C1107013, C1107017 and C1107021](https://pds-rings.seti.org/holdings/volumes/VGISS_8xxx/VGISS_8206/DATA/C11070XX/) between 11:52 and 12:00 UTC.

The clear frames sample about 149 and 144 km per original pixel at disk center, near 15° phase. The [later close-up](https://science.nasa.gov/photojournal/neptune-great-dark-spot-in-high-resolution/) guides the breakup of the threads. Fine strands, cloud heights, polar color and the stretches between exposures are interpretations. All lighting comes from the renderer.

![Irregular gaps in the high cloud at the southern edge of the Spot in V89b, Cycles and Sol](match-detail.png)

The weather rotates as one field in `IAU_NEPTUNE`. SPICE sets the spin, pole and sunlight at every date. The Great Dark Spot sits at 90° E, 22° S. A rough fit to the [Voyager geometry](https://pds-rings.seti.org/holdings/metadata/VGISS_8xxx/VGISS_8206/) puts the smaller oval around 243–251° E. The drawing places it farther east at 263° E, 54° S to preserve the approved spacing. These longitudes serve the composition. Clouds stay fixed relative to each other.

North is +Z and east runs from +X toward +Y. The maps meet at 180° and follow planetographic latitude on the 24,764 × 24,341 km oblate figure. Camera latitudes are planetocentric. The `camera.lon` values in the study record measure east from the storm. Use `eye_east_deg` for the viewer.

## Color and the bright limb

[Irwin et al. (2024)](https://doi.org/10.1093/mnras/stad3761) guide the blue-green disk. Integrating the [Payne et al. spectra](https://doi.org/10.5281/zenodo.17470005) against sunlight and the CIE 1931 2° observer gives linear sRGB geometric albedos of (0.289, 0.465, 0.561) for Neptune and (0.381, 0.533, 0.560) for Uranus at equal illumination. The illustration enhances local storm and cloud contrast. The [material](../../../src/scene/neptune.glsl) softens highlights above 0.86 and compensates for the nominal Sol tone curve at exposure 1.5. The final viewer pass applies bloom, tone mapping and the display transfer.

![The storm near the bright limb in V89b, a single composite map on the previous material, and the two-map Sol treatment](cases.png)

A single composite map left too much of the deep storm visible at the limb. Two maps let the high clouds retain contrast longer as the light path through haze grows. The shader estimates partial pixel coverage on the oblate outline to reduce stepping during approach. Very oblique paths and crescent brightness remain approximate.

At the bright limb, mean absolute error against V89b fell from 7.92 to 0.38 levels per 8-bit channel in the comparison above. Across 22 matched Sol views, the 95th percentile stayed within two levels where the brightest reference channel exceeded 35. These comparisons test agreement with the illustration. Cycles shares the weather fields and light model.

## Scope and cost

Rings and arcs are deferred. The [Adams ring](https://pds-rings.seti.org/neptune/neptune_rings_table.html) spans roughly 0.05 pixel at the scale of a 150-pixel disk. [Voyager’s long exposures](https://science.nasa.gov/photojournal/rings-of-neptune/) show the rings at high phase with the crescent saturated. Modeling the arcs would also require longitude-dependent brightness and independent motion.

The 512-pixel startup pair transfers 143,351 bytes. The 2,048 and 4,096 pairs add 1,762,039 and 5,315,373 bytes respectively. At full focus the maps require about 86.7 MiB including mipmaps and the retained startup pair. On an Apple M4 Pro in Chromium, median full-scene GPU time rose from 2.37–2.54 ms to 2.75–2.80 ms at ordinary focus.

## Repeat the portrait

In Sol, select **Controls → Guides → Focus → Neptune**. At the initial epoch the main storm is largely hidden. At 40° daylight phase on 1 January 2000 UTC, look near 15:42 for the storm, 17:55 for the sunlit limb and 23:41 for the reverse. Open **Help → Sources & credits → Neptune** for sources and assumptions.

For a fixed comparison, run `pnpm planet:preview --body NEPTUNE --level full`. Open the [body preview](../../planet-preview.md#repeat-a-camera) with `?view=review` on an 884 × 884 canvas and enter this in the browser console.

```js
window.planetPreview.setView({
  longitude: 80,
  latitude: -20.854889,
  distance: 2.99367695,
  fov: 47.993227,
  roll: 18.64,
  phase: 40,
  display: 'shipped',
  layer: 'all',
})
```

Change longitude to 30° for the bright limb or 260° for the quiet hemisphere. Compare `deep`, `upper` and `clear` at the same pose. For the 150-pixel disks use `--level medium`, a 176 × 176 canvas, distance 13.276309 and field of view 10.12963°. In Sol, zoom from the distant view through focus. The cloud groups should hold their positions as the sharper maps arrive.

## Credit

Voyager 2 ISS, NASA/JPL-Caltech and the [NASA PDS Ring-Moon Systems Node](https://pds-rings.seti.org/voyager/iss/calib_images.html), M. R. Showalter, M. K. Gordon and D. Olson (2013), VG2-N-ISS-2/3/4/6-PROCESSED-V1.0. Color calculations use the [Payne et al. (2026)](https://doi.org/10.3847/PSJ/ae2feb) supplement under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and the [CIE observer](https://doi.org/10.25039/CIE.DS.xvudnb9b) under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). See the [Orrery image credits](../../../CREDITS.md).
