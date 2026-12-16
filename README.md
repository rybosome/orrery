# Orrery

An interactive planetary-system viewer built with Vite, React, TypeScript and SPICE ephemerides.

[Explore the Solar System](https://orrery.ryboso.me/sol) · [Explore TRAPPIST-1](https://orrery.ryboso.me/trappist-1) · [What we know about TRAPPIST-1](custom-kernels/trappist-1/README.md)

Share the current view from **Controls → System → State**. New links use `/<scene>/s/<payload>`. Existing share links continue to open the saved Solar System view.

![orrery screenshot](public/orrery-earth-lighting.png)

[Image credits](CREDITS.md) · [Registering artwork and textures](assets/README.md)

## Development

From repo root:

- `pnpm install`
- `pnpm run dev`

Most scene content is declared in TypeScript. See [Scene authoring](docs/scene-authoring.md) for the Sol package, asset paths, and validation steps.

To inspect a planetary material and watch for rebakes, run `pnpm planet:preview --albedo public/static/textures/planets/mercury.jpg`. See [Live planet material preview](docs/planet-preview.md) for normal maps, lighting controls and PNG captures.

For new artwork, see the [planet art workflow](docs/planet-art/README.md), the [seven TRAPPIST-1 design briefs](docs/planet-art/trappist-1.md) and the [reproducible Blender and material pipeline for b](tools/planet-art/trappist-1b/README.md).

## NAIF kernels

This viewer ships a small set of **NAIF Generic Kernels** as static assets under `public/static/kernels/naif/`:

- `lsk/naif0012.tls` (LSK)
- `pck/pck00011.tpc` (PCK)
- `spk/planets/de432s.bsp` (SPK)

These kernel files are redistributed **unmodified**, consistent with NAIF's rules:
https://naif.jpl.nasa.gov/naif/rules.html

See [Custom SPICE kernels](custom-kernels/README.md) for developing and publishing system-specific kernel packs.

## Scripts

From repo root:

- `pnpm run format` (auto-format)
- `pnpm run format:check` (CI)
- `pnpm run lint`
- `pnpm run lint:fix`
- `pnpm run build`
- `pnpm run typecheck`
- `pnpm run test`

## Conventions

### Frames / world space

- Canonical world (inertial) frame: `J2000`.
- Handedness: follow SPICE conventions for the requested frame (for `J2000`, treat it as a right-handed inertial frame).

### Time

- `et` is **ephemeris time** in **seconds past the J2000 epoch**.
- In this codebase we represent it as a plain `number` (`EtSeconds`).

### Units

- Positions are expressed in **kilometers** (`positionKm`).
- Velocities are expressed in **kilometers per second** (`velocityKmPerSec`).
- Radii (for rendering) are expressed in **kilometers** (`radiusKm`).

### Scaling to renderer units

SPICE scales are huge for typical WebGL scenes.

- `1 threeUnit = 1,000,000 km` (`kmToWorld = 1 / 1_000_000`)

Tune this depending on camera near/far planes, desired look, and precision.

## Precision strategy

WebGL vertices end up in 32-bit float space; solar-system-scale positions (e.g. 1 AU in km) lose fine detail when used directly as world coordinates.

- Query body positions in the scene’s declared frame and relative to its observer. Sol uses `J2000` and `SUN`.
- Pick a **focus target** (defaults to Earth).
- Each update, compute delta between body and focus position.
- Convert delta into renderer units and assign to Three.js object positions.

### Frame transforms

`spice.kit.frameTransform(from, to, et)` returns a rotation matrix. Call `.toColMajor()` to obtain a `Mat3`.

- Representation: a flat `number[9]` in **column-major** order to match Three.js `Matrix3`.
- Indexing:
  - `m = [
  m00, m10, m20,
  m01, m11, m21,
  m02, m12, m22
]`
  - This corresponds to columns `c0=(m00,m10,m20)`, `c1=(m01,m11,m21)`, `c2=(m02,m12,m22)`.

The transform is intended to be applied as:

- `v_to = M(from->to) * v_from`

## Visual regression testing

Playwright e2e tests live in `e2e`.

From repo root:

- `pnpm run e2e`
