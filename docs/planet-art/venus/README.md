# Venus · Into evening

[Production tools](../../../tools/planet-art/venus/README.md) · [Web maps](../../../public/static/textures/planets/venus/) · [Source and rights](../../../CREDITS.md#akatsuki-uvi) · [Material preview](../../planet-preview.md)

![Venus with sunlight from the right and the dark returning fold just above center](approved/tilted.png)

_Approved v1 study for the daylight camera. These images preserve the art direction. The actual viewer also draws the stars._

A long, cool ribbon is the first thing I want you to see. At closer range, look beneath the ribbon and just to the right of center. A darker branch turns under a pale shoulder. Let the clock run. The two layers separate as the bend moves west. Approach the terminator and the smallest branches disappear into the haze before the ribbon does.

## The approved views

| First glance                             | On approach                           | Last light                                               |
| ---------------------------------------- | ------------------------------------- | -------------------------------------------------------- |
| ![The 150 px sweep](approved/glance.png) | ![The shaded fork](approved/fold.png) | ![Daylight reduced to a crescent](approved/crescent.png) |

The [704 px near portrait](approved/near.png) and [approved camera coordinates](../../../tools/planet-art/venus/validation/cameras.json) distinguish the controlled illumination study from the daylight pose using the actual solar direction. The five originals here are byte copies from the [v1 reference manifest](approved/v1.sha256). That manifest also identifies the large local masters, films and full studio controls kept outside the checkout.

## Which parts were observed

Akatsuki UVI’s 365 and 283 nm maps of December 23, 2016 provide the northern sweep, the turbulent return and the shapes of the smaller curls. The observation times differ. The earlier map moves west by about 0.2° for registration. The pair is a close candidate for [Kevin M. Gill’s processed portrait](https://commons.wikimedia.org/wiki/File:Venus_-_December_23_2016.png), whose exact source selection is uncertain. No photograph is used as a lit texture.

About 22% of the globe has high confidence in this pair. The masks give full weight to observations across 20.68% of the sphere, blend across 7.67% and reconstruct the remaining 71.65%. At J2000, the largely inferred side presents a different hook below a sweeping band. Its location, altitude separation, fine filaments and moving polar structures are interpretations. [Field construction and replay](../../../tools/planet-art/venus/fields/README.md) preserve the masking and input product details.

Visible color was estimated separately from [MESSENGER MDIS](https://pds-imaging.jpl.nasa.gov/data/messenger/MSGRMDS_2001/CDR/2007_156/) using five filters from 433 to 699 nm. The cream palette preserves the weaker blue response. The art deliberately gives ultraviolet structure more contrast than the visible images show. These clouds hide the rocky surface through every phase.

## How to look

Select Venus in Sol. The ordinary focus has a 40° phase angle, the Sun to the right and projected north 21° left. Earth remains the opening view. [The former home camera](../../../tools/planet-art/venus/validation/old-focus.json) is available as a saved view. To see the benchmark weather, use the tilted camera from the register at the 2016 exposure time. Different dates show different cloud longitudes.

At 60× an equatorial feature moves 3.325° west relative to the figure in a real minute. The direction and speed follow short-interval tracking of ultraviolet clouds. The lower proxy moves at 83.3% of the upper rate. Shear and meridional displacement vary smoothly with time but stay bounded. This reversible approximation cannot reconstruct the real weather over a century. The [wind comparison](../../../tools/planet-art/venus/validation/tracking.md) separates the clock, figure and camera.

The [Venus shader](../../../src/scene/venus.glsl) evaluates two reflecting levels on a sphere with a high haze. A distant uniform-cloud fit follows [Mallama and Hilton](https://arxiv.org/abs/1808.01973). The curve above 160° uses a separate fitted forward source. The 170° integral is about 3.42% of the full disk. The interior gradients of the uniform controls differ from normalized MESSENGER profiles by 1.0–1.7% RMS. The daylight maximum is too central. The narrowest arcs are sensitive to screen sampling, and no detailed microphysical or refractive solution is implied.

The runtime keeps a 512 × 256 pair and promotes the focused disk to 4096 × 2048. The two tiers transfer about 0.29 and 10.21 MB respectively. Keeping both resident with RGBA8 mip chains would cost about 86.7 MiB before CPU copies or render targets. A failed promotion retains the smaller fields. Reduced-memory devices keep the startup maps. See [the integration checks](../../../tools/planet-art/venus/validation/viewer.md).

Images and maps adapt [Watanabe et al., ISAS/JAXA DARTS, Akatsuki UVI](https://doi.org/10.17597/isas.darts/vco-00300) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) through reprojection, filtering, color interpretation, simulated light and reconstructed circulation. MESSENGER data courtesy of NASA/Johns Hopkins University Applied Physics Laboratory/Carnegie Institution of Washington.
