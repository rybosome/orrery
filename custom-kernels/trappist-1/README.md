# TRAPPIST-1 custom kernels

The workspace starts with [candidate sources](research/sources.md) from the existing appearance plan. The eventual kernel pack will supply positions and velocities for the host star and seven planets, along with any supported body-fixed orientations. Selection of the orbital solution, reference frame, and playback interval is open.

## Handoff to scene and appearance authors

- Agree on stable viewer body IDs and document how each maps to its SPICE target. Record the observer and reference frame used for state queries.
- Use sourced physical radii for the scene and keep any visual scale in the scene definition. Derive the starward direction from the ephemeris.
- If the pack supplies body-fixed frames, record the pole, longitude origin and direction, and the substellar longitude at a stated epoch. This lets appearance authors place features designed around the star-facing hemisphere.
- Treat synchronous rotation as a candidate modeling assumption. Document the selected spin model separately from the observational inputs.

The [scene-authoring guide](../../docs/scene-authoring.md) documents the viewer's texture longitude offset and asset-loading conventions.
