# Three skies around Kepler-47

[Artwork workflow](README.md) · [Five-body model](../../custom-kernels/kepler-47/README.md) · [Viewer settings](../../src/scenes/kepler47.ts)

**Approved in orbital order** · [The Window](kepler-47b/README.md) on b, [The Bend](kepler-47d/README.md) on d and [The Broken Collar](kepler-47c/README.md) on c.

## What we can measure

Kepler recorded eclipses and transits across the brighter star. [Orosz et al. (2019), Tables 5–6 and §7](https://arxiv.org/pdf/1904.07255#page=52) fit those light curves together with velocities of star A. The resulting sizes are much better constrained than the masses. These are the fitted orbital periods and radii, with the authors’ rounded 1σ mass constraints from the [summary](https://arxiv.org/pdf/1904.07255#page=39).

| Planet  | Orbit (days) | Radius (Earth radii) | Mass (Earth masses) |
| ------- | -----------: | -------------------: | ------------------: |
| [b](#b) |        49.46 |          3.05 ± 0.04 |                < 26 |
| [d](#d) |       187.37 |     7.04 −0.49/+0.66 |          about 7–43 |
| [c](#c) |       303.23 |     4.65 −0.07/+0.09 |           about 2–5 |

The nominal 2.07 Earth masses for b comes with errors of −2.07 and +23.70. The authors infer substantial hydrogen and helium envelopes for **d and c** from their low densities. For b, a cloud-covered planet is one way to explore a body this large. The [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/overview/Kepler-47) still lists the 2012 and 2019 solutions for b. We found no measurement of its spin, pole, atmospheric composition or visible weather.

## What we assume

[Tidal calculations](https://arxiv.org/abs/2105.02336) predict spin under particular dissipation assumptions. [Banik (2025), Appendix B](https://arxiv.org/pdf/2501.09644#page=13) tries a 16-hour day borrowed from Neptune and a 7.45-day case tied to the binary in circulation experiments. Neither establishes a day length for b. The [kernel pack](../../custom-kernels/kepler-47/pack.json) supplies positions without a body-fixed frame. Use orbital north as a camera reference. For b’s illustration, use a 16-hour prograde turn and face the prime meridian toward the daylight camera at arrival. Use the same convention for d with a 20-hour turn.

Compare equally sized, north-up disks at 48° phase with the key on the right. Then check the real arrival on 13 May 2011. From b, the suns are 6.745° apart and A spans 1.658°. A lights the planets. B glows. The opening view shows only a thin sunlit edge, so give the limb its own test. The daylight camera for d stays at 45°. Use a separate 48° view for its study. The colors and weather below are inventions.

## b

**[The Window](kepler-47b/README.md).** Keep K1’s long teal opening inside the warm ivory haze. Preserve W1’s rounded northern bank and uneven southern comb, with a clear dark lane beyond the tips. Let H1’s fine, translucent strands cross quieter rows of blue-green cloud. Let the thicker knots cast L2’s soft, offset shadow in low light.

At 150 pixels look for one dark taper, broad end inside the limb. [K1](kepler-47b/approved/K1.png) governs placement and palette, [W1](kepler-47b/approved/W1.png) the silhouette and width of the gap, [H1](kepler-47b/approved/H1.png) strand spacing and overlap, and [L2](kepler-47b/approved/L2.png) depth at grazing incidence. These are the four [approved illustrations](kepler-47b/approved/record.json).

At 19,453.205 km radius, one pixel across a 150-pixel disk represents about 259 km on average. A 4,096-wide atlas samples 29.84 km at the equator, a 16,384-wide one 7.46 km. Give the opening thousands of kilometres of width. Save the narrow streaks for a regional view.

## d

**[The Bend](kepler-47d/README.md).** A long slate-blue wind lane sweeps across the disk and turns south on the sunlit side. The quieter north leaves the turn visible at 150 pixels. Inside the turn the shorter lanes widen into irregular cells. Keep the outer lane open. Where walls meet, let the pale cloud tops rise and cast soft shadows across the blue haze below.

The [four approved illustrations](kepler-47d/approved/record.json) replace the early fork proposal. The first studies explored a split stream, paired vortices and open cells. D3b stretched the cells out. D3b-3 turns the lanes south so their outline differs from b’s diagonal window.

## c

**[The Broken Collar](kepler-47c/README.md).** At 150 pixels, look for a dark indigo step between two white cloud shelves high in the north. Keep most of the southern hemisphere a quiet field of periwinkle. C1b combines the simple silhouette of the first study with the richer violet of the second.

The [four approved studies](kepler-47c/approved/record.json) show how the shelves pass. H1 sets the spacing of the tips. L1 shows small curls unraveling along the northern edge. In L2 a thinner southern sheet lets the lower haze show through. The passage stays open. [Tang et al.](https://arxiv.org/pdf/2510.02201#page=15) favor haze for c in an atmospheric evolution model, but the mass uncertainty also permits clear air. The gap, colors and heights are invented.

## Spacecraft comparisons

- **Whole disk.** [Cassini, Titan, PIA06229](https://science.nasa.gov/photojournal/cassinis-views-of-titan-false-color-composite/), NASA/JPL/Space Science Institute. About 10 km per pixel at 56° phase. Follow the loss of contrast from the mottled interior into the smooth outer haze. The image combines infrared and visible filters in false color. Its hues and Titan’s surface markings do not transfer to b.
- **Regional.** [Voyager 2, Neptune, PIA00058](https://science.nasa.gov/photojournal/neptune-clouds-showing-vertical-relief/), NASA/JPL. At 11 km per pixel, 50–200 km streaks cast narrower 30–50 km shadows. Compare the sunward edge of each strand with its softer shadow on the lower deck. Use that separation to test the lighting. Cloud heights on b remain unknown.

These are viewing references only. [NASA media guidance](https://www.nasa.gov/nasa-brand-center/images-and-media/) generally allows informational use with acknowledgment and no implied endorsement. Respect third-party notices and retain the caption credits under the [JPL terms](https://www.jpl.nasa.gov/jpl-image-use-policy/). No spacecraft pixels enter the artwork.
