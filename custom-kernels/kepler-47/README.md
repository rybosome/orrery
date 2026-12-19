# Kepler-47

[Visit Kepler-47](https://orrery.ryboso.me/kepler-47) · [See the whole system][overview]

Kepler recorded the light of two stars eclipsing each other every 7½ days. Three smaller sets of dips came at irregular intervals. The planets cross a moving target, so even consecutive transits of the same planet can have very different durations. [Orosz and colleagues](https://doi.org/10.3847/1538-3881/ab0ca0) combined those light curves with measurements of the brighter star's velocity to infer how all five bodies move.

You start beside the innermost planet **b** on **13 May 2011**, with the two stars separated in its sky. The gold star is **A** and the smaller orange star is **B**. Moving outward, the planets are teal **b**, amber **d** and lilac **c**. These colors help identify the bodies. Both stars glow, with B brightened for visibility. A alone lights the planets because B contributes about half a percent as much optical light (§2.2). The spheres use the published radii at true scale. No spin or surface features are assumed.

Choose **Scale → Solar** for an overview. This enlarges both stars fivefold and the planets a hundredfold while preserving distances. Turn on **Guides → Labels** and **Orbits → Orbit Paths**. The open tracks follow motion about the common center of mass. Press **R** with A in focus and advance two days to watch both stars change places along their tracks.

## Reading the clock

Playback runs from **14 May 2009 to 11 May 2013**, midnight UTC at both ends, within the Kepler observations. The clock translates the fit's Solar System barycentric time into UTC. Each frame shows the five bodies simultaneously in Kepler-47's own coordinates. Light from one body can arrive before light from another. We account for that delay when checking observations.

This is one fitted history. It reproduces all 43 published model transit times within half a second. The measured times differ by about nine minutes in a typical case. The outer planets can also be several degrees away from the illustrated positions between crossings in sensitivity tests.

## Follow the evidence

1. [Source versions and reuse](research/sources.md), [data extraction](research/results/README.md) and [independent orbital reconstruction](research/analysis/orbital-solution.md)
2. [Five-body model](model/model.json), [event search, later TESS eclipses and uncertainty](validation/README.md)
3. [SPICE release, rebuild and readback](release.md), [browser worker checks](../../e2e/kepler-47-kernel-pack.spec.ts) and [scene](../../src/scenes/kepler47.ts)

[overview]: https://orrery.ryboso.me/kepler-47/s/bVRNbxoxEP0v7pWsdg27IXsrLVFTBQUBVVVVPQy7A1h47a0_gBXKf-_YQJUQ4ML4jd-8NzPmyCpo0AArj8yBWaNj5e-0R98_PWagFt6ysv-QJgPe50XGeZoVnPdYB3tW8oTnPdYKV21YeZcmQ4qk1ttfAUxPv6cn9BzNtJQx0GYp3I-Wlaxjr8QhoUMTRKCbY0Ul82GeFcOiSHgaP0RtwCGBUzQxhVj-elDON6cwyXrMOmxjVBBqK-OXE6HGJ0r-kOf9jBNlNsz5_ZAPLilwOKcMeJanfFDch5R-PyPGoEyoNStXIC32WC0MVk5oRdJb8BbroN9WIDHIP3XzUe--It3Jgwqv5gGdeOlEK0WwGbomQZHXayRLU6Jbe1EjNf7I7Ebvv4cWfD6Eg7OIcDrSdfcoDli_QyQsUdqxgqUkZaUz_nL4UlXSWxL-H7yQBQ0joOLxgMrH4UzBbaIEvCITCn-K2m2mB5KbkBULTSvR0lxewkWyl9GGNHBYaAdyqoVyRETOojfb0ZCaQAxKNDTSer7tLuR22y32Qm1DM994naGq0XzzF9FEY-JRnAwxNUuByj2L9cY9KYfKCkectBIkhAZwDfAo26txI6wVO3wD9a-gL1pqag37tFphBhWL4FRb1xpdobXjQ6utN6T31It34EIrnEDYcqDwWWzxw_0RPYtmsTFIPiX5u8ESU-aOHK9deEpJdjtldn6uaRJey60EtFr6sLxx76gYNXJH7QhLgAqfqD7bIg3T3A3uSepKV96GRYuIpT-IO2Cv_wA
