# TRAPPIST-1 custom kernels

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

Press **R** while focused on b to recenter the ring at the current playback time. Its geography and the solid colors used for c–h are artistic interpretations. The surface alignment leaves the SPICE spin model unchanged.

The [scene definition](../../src/scenes/trappist1.ts) uses the central radii from Agol et al. (2021). Table 6 reports the planet radii in units of 10⁸ cm (1,000 km). Table 7 gives the stellar radius as 0.1192 nominal solar radii, converted with 695,700 km per solar radius. [Paper](https://doi.org/10.3847/PSJ/abd022) · [Authors’ source tables](https://github.com/ericagol/TRAPPIST1_Spitzer/blob/0a417ab77425a016eed2b492efa8a556631ac152/tex/refining_trappist1_ttvs.tex)

![TRAPPIST-1 b in Orrery at physical scale with orbit paths hidden](../../docs/trappist-1b.png)
