# What we know about TRAPPIST-1

[Open TRAPPIST-1 in Orrery](https://orrery.ryboso.me/trappist-1). Select a planet or the star and choose **Research & art**. The numbers in **Model data** describe our reconstruction at the time on the playback clock.

## What did telescopes see?

TRAPPIST-1 dims slightly when a planet passes in front of it. Astronomers call this a **transit**. How much light the planet blocks helps us estimate its size. How often it crosses tells us the length of its year. The planets pull on one another, so the crossings can happen a little early or late. Those small shifts give us clues about the planets’ masses.

[Agol and colleagues (2021)](https://doi.org/10.3847/PSJ/abd022) combined observations from Spitzer, other space telescopes and observatories on Earth. Their [447 measured transit times](research/raw/agol-2021/T1_timings_20191203.txt) include 161 for b and 14 for h. The first column numbers the planets from 1 (b) to 7 (h). See the [guide to the data](research/results/README.md#timing-comparisons) for the other columns.

Webb also measured infrared light as the inner planets moved **behind** the star. When a planet disappears, the light we lose tells us how much it was giving off. You can see the dip in [Webb’s eclipse graph for b](https://science.nasa.gov/asset/webb/rocky-exoplanet-trappist-1-b-secondary-eclipse-light-curve/) and compare [the measurement for c with possible atmospheres](https://science.nasa.gov/asset/webb/trappist-1-c-emission-spectra/).

For e, the timing study includes [49 crossings](research/raw/agol-2021/T1_timings_20191203.txt#L322-L370). During [four later transits](https://doi.org/10.3847/2041-8213/adf42e), Webb measured how much starlight e blocked at different wavelengths. Gas around a planet can absorb some wavelengths more than others. So can patches on the star itself. A team [compared crossings of b and e close together](https://doi.org/10.3847/1538-3881/ae28cb) to try to separate the signals. Flares can change the star’s light even in that short interval.

## What did we infer or assume?

**Motion.** We use the orbits that best fit the transit times in the 2021 study. We calculate how the star and seven planets move under one another’s gravity. The center of mass is the balance point of all eight bodies. The star moves around it too. When the selected planet is also the camera target, the distance and speed in the pane refer to this point. The radius comes from the study, and the orbital period is an average over playback.

**Dates.** Playback covers September 18, 2015 through October 28, 2019. The model fills in the gaps between observations. Extending it past the survey would mean extrapolating. For example, [two later Webb observations of h](https://doi.org/10.3847/2515-5172/ad8b46) showed the planet crossing about half an hour later than [our model predicted](validation/jwst-holdout.csv). That is one reason we keep the clock within the survey dates. [How we checked the orbits](validation/README.md)

**Rotation.** We assume each planet turns once per orbit, with no tilt, so roughly the same side faces the star. [Calculations of tidal forces](https://doi.org/10.1051/0004-6361/201731620) make this plausible. [Other simulations of d, e and f](https://doi.org/10.1093/mnras/stz2113) allow more complicated spins. Timing a transit cannot tell us which part of the surface faces the star.

**Air and rock.** [Gillon and colleagues (2026)](https://doi.org/10.1038/s41550-026-02806-9) tracked the heat from b and c as they orbited. The contrast between day and night makes a thick atmosphere that carries heat around either planet unlikely. On b and c we chose to show exposed rock with little haze. The measurements leave room for other possibilities, including a thin atmosphere.

**Could e have an ocean?** [Glidden and colleagues (2025)](https://doi.org/10.3847/2041-8213/adf62e) found that a nitrogen-rich atmosphere could fit the four Webb transits. An airless planet could fit them too. [Climate simulations](https://doi.org/10.3847/PSJ/ac6cf2) explore what could happen if e had air and a supply of water. Under some assumptions, part of the ocean stays liquid on the side facing the star while much of the planet freezes. The models disagree about how much cloud would form. [NASA’s guide to the observations](https://science.nasa.gov/missions/webb/nasa-webb-looks-at-earth-sized-habitable-zone-exoplanet-trappist-1-e/) explains why we still cannot tell whether e has air or water.

## What did we imagine?

**The Drowned Ring on b.** In our imagined history, impacts left craters in copper-colored rock. Lava filled the low ground, buried parts of the old surface and cooled into dark plains. A broken arc of the older crust rises above the plains. Later impacts cut new craters into them. We chose the colors, drew the terrain and placed the arc in the daylight so you can see it when the scene opens. [How we made the surface](../../public/static/textures/planets/README.md#trappist-1-b--the-drowned-ring)

**The Crossing on c.** Look for a pale plain running through a gap in a dark ridge. Just below the ridge, a faint arc traces part of an old crater. We imagined impacts spreading pale crushed rock across the lowlands. Later, the crust buckled and pushed one edge of the ridge over the rim. [How we made the surface](../../docs/planet-art/trappist-1c/README.md)

**The Cleft on d.** A long dark plain narrows and turns around a pale wedge. In our imagined history, lava buried most of an old crater there. Farther north a younger impact exposed a few bronze-colored fragments. [Webb’s observations of two transits](https://doi.org/10.3847/1538-4357/adf207) left the atmosphere uncertain. The dry surface, sharp limb and colors are artistic choices. [How we made the surface](../../docs/planet-art/trappist-1d/README.md)

**The Breakwater on e.** In our imagined history, ice moving from the dark side catches on a chain of volcanic islands. A warm current keeps a narrow passage open behind the point. Two more islands rise out of the water beyond a thin streak of cloud. We show one moment in this invented weather throughout playback. Move around the planet to see the reflection of the star disappear under clouds and reappear on open water. [How we made the ocean and sky](../../docs/planet-art/trappist-1e/README.md)

**The other planets and the sky.** Each planet from f to h has one flat base color to help you tell them apart. The pale gray on h tells us nothing about ice. We chose the warmth of the starlight and the glow around the star. We also chose how to turn the [Milky Way](#procedural-sky) in the frame and generated the background stars.

## Technical references

The [adopted model](model/model.json) uses Agol et al.'s 2021 eight-body maximum-likelihood solution. It defines the physical scale, local coordinate system, planetary spin assumptions and historical playback interval for the [v1 kernel pack](release.md). The [validation report](validation/README.md) gives the numerical and observational checks behind these choices. The [research handoff](research/analysis/orbital-solution.md) and [source index](research/sources.md) trace the inputs to their authors.

## Handoff to kernel, scene and appearance authors

| Choice            | Adopted convention                                                                                                                                                                                                                                                                                                                        |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Dynamics and time | Newtonian point masses. Start from all eight Cartesian states at BJD_TDB 2457257.93115525. Use the paper's arrival-time convention directly for the model clock.                                                                                                                                                                          |
| Physical scale    | Host mass 0.0898 ± 0.0023 solar masses (Agol Table 7). Keep the planet/star mass ratios. The source uses a unit-mass star and `G = 39.4845 / 365.242²`. Multiply source lengths by `0.0898^(1/3) × 149597870.7` for km. Multiply velocities by this factor divided by 86400 for km/s.                                                     |
| Space             | `TRAPPIST1_AGOL` is a right-handed local inertial frame with the system barycenter at rest. Retain the source axes. +Z points toward the observer, XY is the sky plane, and +Y is orbital north. The roll relative to celestial north is arbitrary. Preserve the star's reflex motion. Subtract the host state for star-relative queries. |
| Playback          | **2015-09-18 00:00:00 UTC through 2019-10-28 00:00:00 UTC**, inclusive. Both endpoints fall inside the observed survey. The [posterior comparison](validation/posterior-summary.csv) quantifies the spread at system-view scale.                                                                                                          |
| Planetary spin    | For b–h use prograde, uniform synchronous rotation about orbital north with zero obliquity. Assign longitude zero to the starward meridian at the dynamical epoch. These are appearance assumptions. Stellar body-fixed orientation is unspecified.                                                                                       |

Within [model.json](model/model.json), `state_file` and `playback.lsk` resolve relative to the JSON file. The state file is pinned by SHA-256. Use its named columns and `body_order` (star followed by b–h). The listed positions and velocities define the initial condition. The accompanying elements reproduce it independently. For reduced date `d = BJD_TDB − 2450000`, the ET label in seconds is `(d − 1545) × 86400`. Keep this TRAPPIST-1 model origin distinct from the Solar System barycenter used to timestamp observations.

For a surface map, take local +Z along the declared pole and local +X along the **planet-to-star** direction at the epoch. Set local +Y to +Z cross +X. Longitude increases eastward from +X toward +Y. Rotate these axes by `+2π × (t − epoch) / period` about the pole with time in days. The seven sidereal periods in the JSON approximate 1:1 spin using mean orbital periods measured across playback. A longitude-zero feature starts at local noon. Its substellar offset varies as the planets speed up and slow down. The [timing summary](validation/timing-summary.csv) includes the maximum sampled offset for each planet.

The [pack release](release.md) records SPICE target IDs, load order, file checksums, coverage, numerical accuracy and regeneration instructions. The [machine-readable manifest](pack.json) provides the names and paths for the scene. Select the local barycenter as observer, the moving host as orbit-guide center and the star as primary light. The [scene authoring guide](../../docs/scene-authoring.md) describes physical radii, visual scaling and texture alignment.

## Procedural sky

The [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/overview/TRAPPIST-1) gives TRAPPIST-1 a Galactic latitude of −56.64891° as seen from Earth. In the opposite direction, Earth lies at +56.64891° along the model’s +Z axis. We treat the distant Galactic plane as parallel at both locations.

The orbit model leaves the roll around that sightline free. We place the projected Galactic pole 40° from +Y toward +X so the Milky Way passes behind b’s dark limb in the opening view. This artistic choice puts the Galactic and orbital planes about 65° apart. Both the diffuse band and the brighter stars use this pole. The stars are generated from a fixed scene seed, so their positions are illustrative.

## Viewer scene

Open `/trappist-1` in a running Orrery deployment. The scene opens on the [Drowned Ring](../../public/static/textures/planets/README.md#trappist-1-b--the-drowned-ring) on b at the midpoint of validated playback, with physical sizes and orbit guides hidden. Horizontal drags orbit around +Y, the system’s north axis. The system preset enlarges the planets by about 32× and the star by 5×. The planetary preset returns to b and restores physical sizes.

Use **Guides → Focus** to visit the other planets. Open a saved view of [The Crossing on c][crossing], [The Cleft on d][cleft] or [The Breakwater on e][breakwater]. Select **Surface** to see b, c, d or e centered with north up. Press **R** to reset the current focus. On b this brings the star back into the frame. The texture alignment leaves the SPICE spin model unchanged.

The [scene definition](../../src/scenes/trappist1.ts) uses the central radii from Agol et al. (2021). Table 6 reports the planet radii in units of 10⁸ cm (1,000 km). Table 7 gives the stellar radius as 0.1192 nominal solar radii, converted with 695,700 km per solar radius. [Paper](https://doi.org/10.3847/PSJ/abd022) · [Authors’ source tables](https://github.com/ericagol/TRAPPIST1_Spitzer/blob/0a417ab77425a016eed2b492efa8a556631ac152/tex/refining_trappist1_ttvs.tex)

![TRAPPIST-1 b in Orrery at physical scale with orbit paths hidden](../../docs/trappist-1b.png)

![TRAPPIST-1 c in Orrery with the pale plains crossing between two broken ridges](../../docs/trappist-1c.png)

![TRAPPIST-1 d in Orrery with a dark cleft winding between pale highlands](../../docs/trappist-1d.png)

![TRAPPIST-1 e in Orrery with a chain of islands between an ice shelf and a bright bank of clouds](../../docs/trappist-1e.png)

[breakwater]: https://orrery.ryboso.me/trappist-1/s/dVRNb9swDP0v2tUxLNlSbN_WLcU6tGjQZBiGYQfFZhIhsuRJcpug6H8fZbdYP5GT-MjHR_I596SRHThJ6nsSpNtBIPXvLMHfn4Q42arBkzpLMyrmZVnmvMpoXnDG5wk5yTtSs5TxnHKaZZmgbJ6XCelVaPakpikr5jybc5pXFcvKqoAZFQnR1h5-xdJZnnJaIS1m8DIrmeAwy_MpYzmRzJAlZ7ziVBRFNi-xFeawKefGak1qnoqCVUjBSuzEKcM2qM66jQo_elKTE3lAUVqewMUpIaygwTKRiaISokwx2ckAGF2CG7EsIX8HacLQTc-UJsQH6MeXQNQ3bthcKbOYuIoK9YsCuWjJClpVTxny-JghGC8qVopqzBAM9xAVKbMj9VZqDwlplYMmKGtQci8HD23U7RupIcqeznRub78C1vAoYjCriF4NOqheqzgeCkVegzO-QZBsN6gW8J73xO_t3XeGR_t8jIFHCTF6ZtvTuTpC-wLRcgPaL4zcaNT1InrdNHrwqPs1Oko_k9h7DGD_8SZLGfajBnjNpgz8VG3YL4_RPRwZZNdr8HiW61iJY1M8fSePaxukXlplAjJF72VxVSe8UReZpVEdXrRdHU6kDm6IYg6n9Z0yh7jMZ9PegGnBfRueVCCNG0PjZZCp2ygw4VLt9uHCBDBeBeTM0gKF4AFeA2y0ymAWnfJe3cIzCI39DPhitcXNkE_brdzMBRnBpfWhd7YB7xfH3vrBodppEy_AtTVwJaO3JT4v1QHe1J_hB9Kt9w5wSo3TvcMypqwCzrsL-Kmhy99Pufn_L_BBAnirh2jd0XWT125xGdEDYOAC-5PgZN8rH2YUtW5tM_jotBEC8vAP
[cleft]: https://orrery.ryboso.me/trappist-1/s/dVTLbtswEPwX9qoIpB7U49a0bpsiQYzYRVEUPdDS2iZMkSofiY2g_96llKB5FT6RM5yd3R35nnRiACtIe0-8sDvwpP1JE_z9SogVvQyOtDSlrMirpqZ53WR5VvCaJ-Qk7kh7RlNW8bpkZcWbqqgob4qEjNJ3ewRZmrM8qzLaZDwredkwOGP4VBlz-BGfZ2lZIKHKasZqyitWw1mez4TlLMLSuqixbFVwzhiWQEY2M26MUqTN07rKWcOwclOURVmVWKRKiLEb6b-NpCUn8gc9KXECG_sEv4KOtCWnvGg4r1MkW-EBb5dgJ4wm5HcQ2odhPqYsIc7DOJ04oq6zYXMl9WLWKpoS7eNcUlZnBWuaR4Y4PjCw_6LJat5MDJ7hFKIjqXek3QrlICG9tNB5aTRaHkVw0EffrhMKou15UZ_M7UfAN2U0EfQqoldBeTkqGdtDo6irscdXCIrtguwBN3pP3N7cfc0ope-P8eLBQrw9N_3pkzxC_wxRYgPKLbTYKPT17Pa661Rw6Psl2kvnhe7gc6yKTZntljw0dC7QkbcB0NS0qKXw-8kYvCwhNXyXvd8vjzEMJQqIYVTgcFfX8SXOgmEgBnFcGy_U0kjtUYlhbzTO74SLG6Ky0HLANferw2mujeDhtL6T-hAn_GQEN6B7sF_CowuUsdPVtC5UGjYStL-Uu72_0B60kx41aVqgEdzKSyCb8hP0YpDOyVt4AmHYnwAfjDI4GPJuuxWbisdpBb00zo_WdODc4jgaFyy6nSfxDFwbDVciBl7g8VIe4NX7c_xshvXeAnapsLs3VCbKymO_O4-fH0b_bcrNvz-H_xDAGRVinqcozgG8xWHECICGC6xPvBXjiDE5Y-h1a7rgYvwmCNP_Fw
[crossing]: https://orrery.ryboso.me/trappist-1/s/dVPLbtswEPwX9ioLJCVRj1vTJmiKBDFiF0VR9EBLa5swRaokldgI8u9dyilqJyl00s4-ZnaHT6SVPThJmicSpNtAIM1PmuD3KyFOdmr0pKEp5ZSyjJdC0JLSoqJZQg7ykTQcoTrPRFnnomKCsoQMKrRb0rCU1oxnlPOiyivBS5gxkRBt7e5HrJzlacE4qwsmspIVVclglmHbmDA_tpjxNBcFq2nGq4oVQvAcc_gx595qTZoq5aKueZYVOCcvqcApZUKsW6nwbSANOZBnpKTlAVzUCGEBLWkKQUVeC1GlmOxkAIzOwU0YTcjvUZow9sffFDX5AMP0JxD1rRtXt8pcHnvlNe5DoPyUVTxndf03Q-5fMgRSq3kl6ilDcFxDZKTMhjRrqT0kpFMO2qCsQcqDHD10kbdvpYZI-3ikK_vwGbCmiCRGs4jo7aiDGrSK8uLytTSo8Q2CzTaj6gCv-UT81j5-xYvSj_sYeKEQoxe2O1ypPXRniJYr0P7SyJVGXmfRu7bVo0fe5yiOm04wl2E7jYTXxcrAd9WF7XwfrVLgeNkPGjxe4S5WokqGl-7lfmmD1HOrTMBODFnTuJkDnqSPnaVRPR6wW-wOpAlujEp2h-WjMru4uxNx92A6cF_GE5JuCk2HwE79SoEJN2qzDdcmgPEqYE-a5kgE9_0a4JMzRnPZK-_VA5xA6OMT4JPVFo9APqzXclUKMoFz68PgbAveX-4H60eHbI-bOAOX1sCtjFaW-HujdvCm_gLfQ7_cOkCVGtW902VKWQTUuwn4stDU76fc_3vy_0kAb_UYnTqZ7GitB1xGdCsYuMb5JDg5DMqHGUOua9uOPhprglry_Ac
