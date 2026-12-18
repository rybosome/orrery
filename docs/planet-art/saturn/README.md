# Saturn · Honey and pearl

[The B2 benchmark](benchmark/B2.json) · [Fourteen original frames](benchmark/frames/) · [Camera register](../../../tools/planet-art/saturn/stations.json) · [Rebuild the fields, studio and viewer comparisons](../../../tools/planet-art/saturn/README.md)

![Northern portrait from Sol, with the curved planetary shadow on the left and the warm equatorial belt in sunlight](../../saturn.png)

The northern portrait looks down from 26° at a phase of 40°. Its Sun comes from 4 January 1990, 22:19:31.7 UTC. The warm belt near 18° N and the thin ivory strip below it should still read in the [150-pixel study](benchmark/frames/B2-glance.png). Sol opens on Earth. Choose **Controls → Guides → Focus → Saturn** to see the hemisphere appropriate to the current date. At the starting epoch it is the southern one.

## Approval and evidence

B2 was approved on 17 December 2026 Pacific. It combines stronger belt separation and color variety with a warmer amber. Keep the [exact color treatment](benchmark/B2.json), the first OPAL rotation of 29 August 2025 and the complementary [camera settings](benchmark/stations.json). The northern pole of the study was a color guide. The [finished v06 artwork](../../../tools/planet-art/saturn/manifest.json) received separate approval for publication on 18 December. The original two JSON records and 14 study PNGs retain their approved bytes. The reference photographs and historical study sources named inside the records live in the external archive.

| Study                                                                                                                                       | What to check                                                                                                                                                                                                                            |
| ------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [Northern system](benchmark/frames/B2-north.png) · [Ordinary focus](benchmark/frames/B2-focus.png) · [Night](benchmark/frames/B2-night.png) | The cool cap stays muted and the globe carries the strongest color. Judge global brightness against [Cassini’s portrait](https://science.nasa.gov/photojournal/the-greatest-saturn-portrait-yet/).                                       |
| [Clouds](benchmark/frames/B2-clouds.png) · [Pole](benchmark/frames/B2-pole.png)                                                             | Preserve broad quiet areas around the narrow jets. Compare the polar current with [the approach to solstice](https://science.nasa.gov/photojournal/saturns-hexagon-as-summer-solstice-approaches/).                                      |
| [Lit](benchmark/frames/B2-lit.png) · [Unlit](benchmark/frames/B2-unlit.png) · [Ansa](benchmark/frames/B2-ansa.png)                          | Watch the outer B ring darken against the translucent material. Check [Luminescent Rings](https://science.nasa.gov/resource/luminescent-rings/) and [Shadow and Ringshine](https://science.nasa.gov/photojournal/shadow-and-ringshine/). |
| [Limb](benchmark/frames/B2-brow.png) · [Threads](benchmark/frames/B2-threads.png)                                                           | The foreground moves across the shadow family. Compare [Colorful Threads and Shadows](https://science.nasa.gov/photojournal/colorful-threads-and-shadows/).                                                                              |

## Through the C ring

![The C ring crossing its own shadow with the limb in the foreground below](threads.png)

Track the same patch of cloud during the first five seconds of the [camera passage](../../../tools/planet-art/saturn/passage.py). As the sightline moves inward from 94,869 to 73,468 km, sunlight reaches that cloud through the same 82,376 km radius. This separates a translucent band seen in projection from its shadow on the planet. Continue past the curved planetary shadow at 11 seconds, cross the ring plane at 14.6 seconds and look through the other face.

![Saturn seen through the unlit face with the outer B ring dark and a bright inner band](unlit.png)

[The renderer](../../../src/scene/saturn.glsl) treats solar elevation, observer elevation and phase independently. The [ring reduction](../../../tools/planet-art/saturn/rings/README.md) evaluates angular transmission in the 1 km profile before averaging over each pixel footprint. The 2008 β Cru occultation sets the radial structure. Calibrated Cassini ISS scans constrain visible scattering. A bounded contrast cue comes from [PIA11142](https://science.nasa.gov/photojournal/a-full-sweep-of-saturns-rings/). The two edges of Encke fall within half a pixel of their geometric locations at the dedicated camera. A half-contrast measurement in Sol gives 294 km for the 322 km interval.

The oblate figure casts its shadow on the sheet. Each sunlit cloud point also traces toward the Sun through that sheet. Both paths use the physical Sun distance, independent of the body scale slider. A fit to independent [solid-angle calculations](../../../tools/planet-art/saturn/studio/checks/exchange.py) approximates ringshine and Saturnshine. Light exchange increased summed green by 1.71% and 5.93% at the two faint Cassini geometries. Those numbers depend on viewing direction and phase.

## Weather and time

![Approach to the north pole showing the reconstructed jet and vortex](pole.png)

[Hubble OPAL](https://archive.stsci.edu/hlsp/opal) supplies repeat observations to distinguish consistent clouds from obscuration and artifacts. The [atmosphere reconstruction](../../../tools/planet-art/saturn/fields/README.md) retains measured belts, enhances visible color and synthesizes hidden clouds, fine turbulence and polar structure. The 2019 red map informs the sixfold polar pattern. The [phase model](https://ps.phys.uh.edu/Publications/Dyudina_ApJ_2016.pdf#page=6) guides the high-phase response.

The fields stay fixed in IAU_SATURN, including seasonal cloud colors. DE432s supplies the system position (6), and the physical figure uses Saturn (699). The live pole, spin, lighting and shadows follow SPICE. Compare [low Sun](https://science.nasa.gov/photojournal/post-equinox-color/) with [low observer elevation](https://science.nasa.gov/resource/tourniquet-shadows/). The same ring opening can accompany very different shadow widths.

At extreme phase the polar limb still runs dark. The thin material can look too bright at low Sun in blue-filter comparisons. The D ring and Roche Division are approximate. The narrow F ring is azimuthally averaged, without clumps, eccentric motion or spokes. Diffuse components beyond F would need a different scale or exposure. The viewer does not attempt to reconstruct historical storm positions.

## Credit

Hubble observations by NASA, ESA, A. A. Simon, M. H. Wong and the OPAL team, STScI/MAST, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cassini ISS by the Cassini Imaging Team, NASA/JPL/Space Science Institute, NASA PDS. UVIS stellar occultations by J. E. Colwell, R. G. Jerousek, T. M. Becker and L. W. Esposito, NASA PDS. See [the OPAL acknowledgment](../../../tools/planet-art/saturn/fields/README.md#credit), [source records](../../../tools/planet-art/saturn/rings/sources.json) and [per-image adaptations](../../../CREDITS.md).
