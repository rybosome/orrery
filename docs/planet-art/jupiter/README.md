# Jupiter · the wake behind the Great Red Spot

[Production tools](../../../tools/planet-art/jupiter/README.md) · [Cloud sources and controls](../../../tools/planet-art/jupiter/fields/README.md) · [Blender assembly and validation](../../../tools/planet-art/jupiter/studio/README.md) · [Runtime maps](../../../public/static/textures/planets/jupiter-2019/)

![Orrery’s oblate Jupiter at 40 degrees phase](../../jupiter.png)

A dark fold returns beneath a bright plume west of the Spot. It is small enough to test both the resolution of the maps and the way the atmosphere obscures structure near the limb. Look for it at 53.7° E, 17.4° S planetographic. Its neighbor is a much quieter white zone.

The benchmark was approved as **B3** on 17 December 2026, with the terracotta core and wake definition both at full strength. The finished **v05** artwork and renderer were approved the same day. The control compares the same lighting, framing and color reference throughout.

| Approved B3 study                          | Cycles reference                            | Interactive Sol          |
| ------------------------------------------ | ------------------------------------------- | ------------------------ |
| ![Observation study](approved/B3-wake.png) | ![Layered Cycles material](cycles-wake.png) | ![Viewer crop](wake.png) |

[Original disk](approved/B3-disk.png) · [160 px color](approved/B3-thumb.png) · [Value study](approved/B3-gray.png) · [Study settings](approved/settings.json) · [Filter and projection parameters](approved/parameters.json). The original study manifests include historical names for alternative studies. The [portable benchmark](../../../tools/planet-art/jupiter/fields/benchmark.py) reproduces the four approved images from the archived observations.

## View and weather

The default Sol arrival is Earth. Select **Controls → Guides → Focus → Jupiter** to see the hemisphere that the real rotation presents. Press **R** to return to a sunlit portrait. Use **Help → Sources & credits → Jupiter** to see the sources and model limitations. The Spot can be on the far side.

The comparison camera sits 4.6 equatorial radii from the center at 59.2715° E on the equator, north up. The simulation clock is 2 May 2021, 02:33:30.3 UTC, an instant chosen for the subsolar geometry. The weather represents 26 June 2019 at every date. The System III frame carries it without differential rotation or evolution. DE432s supplies the position of the Jupiter system barycenter (5). The physical planet is 599. Mean radius stays 69,911 km. The projected figure uses 71,492 km equatorial and 66,854 km polar radii.

## What informs the artwork

- The [Hubble OPAL](https://archive.stsci.edu/hlsp/opal) Cycle 26 rotation A maps give registered belt edges, the storm and its wake. The [input record](../../../tools/planet-art/jupiter/fields/opal.json) lists seven filter files, timing, SHA-256 values, scaling and Minnaert corrections. OPAL has already navigated the rotating weather and removed the broad limb trend. Reapplying those corrections would exaggerate the contrast.
- B3 is a deliberately enhanced visible-light reconstruction. The v05 field repairs residual channel errors and missing data. The polar caps, small eddies and internal flow are reconstructed. Methane and visible signals suggest relative cloud levels. They cannot uniquely determine the geometric height, composition or pressure of a plume. No illumination is baked into the shipped maps.
- The material infers two cloud components from the corrected normal color, then applies finite optical paths to the Sun and observer. A separate forward-scattering term adds light to the view. The disk-wide residual follows the ratio of [Cassini phase curves](https://arxiv.org/abs/1610.07679) to a numerical integration of the layered model. A [green-filter profile](../../../tools/planet-art/jupiter/studio/README.md#calibration-inputs-and-limits) at 120° constrains how far inside the edge the crescent peaks. The fit beyond 140° is uncertain.
- At a fixed Sun over the hook, the calibrated preview retains about 94% of haze-free contrast near the center and 75% at the last oblique station. The measurement compares one registered patch at each angle. The distant phase sweep measures total relative brightness separately. The 2017 [JunoCam close-up](https://www.jpl.nasa.gov/images/pia21395-jupiters-great-red-spot-revealed/) and 2022 [crescent mosaic](https://www.jpl.nasa.gov/images/pia25013-a-view-of-crescent-jupiter-from-juno/) served as independent comparisons after the fourth pass. No Juno imagery is used in the maps.

## Choices to retain

The first proof scattered light twice and turned the core pink. Inverting a reference haze path restored the pigment. A later residual alignment adjustment removed a small colored fringe on the shoulder. The final tracer pass replaced a converging streak at the center with asymmetric circulation while preserving the broad color pattern. The finest folds remain smoother than the enhanced spacecraft close-ups.

A 4K global color field and a 2K optical field preserve the whole disk. Two registered surveys share a 2048-square atlas to retain the return flow close up. The 8K global export improved the secondary ovals but used about 182 MiB including optical data and mipmaps. The selected combination uses about 75 MiB at full focus. On an Apple M4 Pro in Chromium over loopback, Jupiter used 53,940 bytes at startup, with 5,240,339 additional bytes on full focus. The median interval between settled draws was 8.3 ms. The largest transition gap was 125 ms. These are desktop results.

## Credits

Weather observations by NASA, ESA, A. A. Simon, M. H. Wong and the OPAL team. [OPAL maps at MAST](https://doi.org/10.17909/T9G593) carry [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Orrery combines and reprojects filters, adjusts color and definition, repairs joins, synthesizes cloud structure and renders new views. The [asset records](../../../CREDITS.md) identify the transformations and source of each image.

OPAL acknowledgement

> This work used data acquired from the NASA/ESA HST Space Telescope, associated with OPAL program (PI: Simon, GO13937), and archived by the Space Telescope Science Institute, which is operated by the Association of Universities for Research in Astronomy, Inc., under NASA contract NAS 5-26555. All maps are available at http://dx.doi.org/10.17909/T9G593.

Crescent calibration uses Cassini ISS data, C. P. Porco, [NASA Planetary Data System](https://doi.org/10.17189/1520210) and the Ring-Moon Systems Node. JunoCam comparisons are credited to NASA/JPL-Caltech/SwRI/MSSS with processing by Kevin M. Gill. No endorsement is implied.
