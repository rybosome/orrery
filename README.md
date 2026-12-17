# Orrery

Orrery is an interactive 3D planetary-system viewer that runs real [SPICE](https://naif.jpl.nasa.gov/naif/toolkit.html) ephemeris calculations directly in the browser. Powered by [`tspice`](https://github.com/rybosome/tspice) (a TypeScript/WebAssembly wrapper for NASA's SPICE toolkit), Three.js, and React, it renders real orbital geometry while clearly separating measured observations from modeling assumptions and artistic interpretation.

[Explore Sol (our system)](https://orrery.ryboso.me/sol) · [Explore TRAPPIST-1](https://orrery.ryboso.me/trappist-1)

![Earth and Sun in Orrery](public/orrery-earth-lighting.png)

## Scenes

- **Sol (`/sol`)** — The Sun, eight planets, and Earth's Moon from 1950 to 2050 UTC, computed from unmodified NASA NAIF generic kernels.
- **TRAPPIST-1 (`/trappist-1`)** — The nearby ultra-cool dwarf star and its seven rocky exoplanets from 2015 to 2019 UTC, driven by a custom eight-body SPICE kernel pack fit to transit-timing observations (Agol et al. 2021). Selecting any body opens **Research & art**, separating telescope measurements, orbital and spin assumptions, and artistic interpretation such as _The Drowned Ring_ on b and _The Crossing_ on c. See [What we know about TRAPPIST-1](custom-kernels/trappist-1/README.md).

In either scene, click or tap any body to focus it and inspect live SPICE state vectors and physical properties. Expand **Controls** to scrub or play time, toggle orbit paths, labels, or reference axes, switch between `planetary` (true-to-scale) and `solar` (system-wide) presets, or generate a shareable snapshot link under **Controls → System**. Press `?` in the viewer for full camera controls and keyboard shortcuts.

Open [**Controls → Atlas**](docs/star-atlas.md) to explore the solar neighborhood and zoom out to the Milky Way. Select the orange marker in the chart or the sky to travel between systems. The [atlas notes](docs/star-atlas.md#sources-and-adaptations) cover projection, catalog sampling, image credits and licenses.

### Comparing distances

Open [Sol](https://orrery.ryboso.me/sol) and [TRAPPIST-1](https://orrery.ryboso.me/trappist-1) at the same window size. Earth and b share a 50° lens and a 30,000 km field across the shorter dimension at the planet’s center. Both stars and planets are at true size. The scale bar measures distance at the camera target.

- **Guides → Face the star** frames the focused body with its star at the current time. **Surface** returns to the detailed views of b and c.
- **Guides → 1 light-min** shows the same distance from each star. Count the planets inside the bright dashed circle. The smaller dashed rings or grid adapt to zoom. The solid lines trace orbital paths.
- **Scale → system** views the orbital plane from 45° above it. It enlarges planets 20× and the star 5× in both systems. The field spans 300 million km in inner Sol and 30 million km in TRAPPIST-1. The original **solar** preset keeps each scene’s individual enlargement settings.
- **Scale → Fit system** frames the outermost planet at true size. The zoom slider uses the same logarithmic range in both systems.
- With orbits or distance guides on, small markers identify distant planets. Click or tap a marker in **system** to inspect the planet at true size.

Choose **Fit system** from each arrival to compare the time it takes to reach the outermost planet. The zoom covers four distance doublings per second between short ramps. Drag or scroll to take control. The reduced-motion setting skips the flight.

With the controls collapsed, press **▶ 1h/s** in the upper right of a system view to advance one simulated hour per second. Watch b complete an orbit in about 36 seconds while Earth barely moves over that interval. **Time** still offers the full range of speeds for each scene.

## Running locally

Requires Node.js 22+ and `pnpm` (pinned via `packageManager` in `package.json`).

```sh
pnpm install
pnpm run dev
```

`pnpm install` automatically syncs the `tspice` WebAssembly backend into `public/static/backend-wasm/`. The local dev server opens `/sol` by default and serves `/trappist-1` at `/trappist-1`.

### Commands

| Command                   | Purpose                                                                       |
| ------------------------- | ----------------------------------------------------------------------------- |
| `pnpm run dev`            | Start the local Vite development server                                       |
| `pnpm run build`          | Verify image attribution, sync WASM assets, and build for production          |
| `pnpm run test`           | Run Vitest unit tests                                                         |
| `pnpm run e2e`            | Run Playwright end-to-end and visual regression tests (`e2e:ui` for UI mode)  |
| `pnpm run lint`           | Run ESLint (`--max-warnings 0`, including JSDoc checks on exported APIs)      |
| `pnpm run typecheck`      | Run TypeScript type checking (`tsc --noEmit`)                                 |
| `pnpm run format`         | Auto-format files with Prettier (`format:check` to verify without writing)    |
| `pnpm run assets:check`   | Verify image attribution records, generated credits, and SHA-256 digests      |
| `pnpm run planet:preview` | Launch the standalone live material preview server for planetary surface maps |

## Architecture & repository guide

A few core conventions tie the codebase together:

- **Data-driven scenes (`src/scenes/`):** Each planetary system is a typed `SceneDefinition` declaring its SPICE kernel pack, inertial frame and observer, body roster, UTC coverage window, and camera/scale defaults. Routes resolve to `/<scene>` and shareable view snapshots to `/<scene>/s/<payload>`.
- **In-browser SPICE with floating-origin rendering (`src/spice/`, `src/scene/`):** Ephemeris math stays in double-precision kilometers (`km`), kilometers per second (`km/s`), and SPICE ephemeris time (`ET`, seconds past J2000). Because 32-bit WebGL coordinates lose precision at interplanetary distances, each update rebases all body positions relative to the focused body before converting to world units (`1 world unit = 1,000,000 km`).
- **Checked-in kernels & verified images (`public/static/`, `custom-kernels/`, `assets/`):** Runtime kernels and maps ship as static assets. Every tracked image in the repository must be registered in [assets/attribution.json](assets/attribution.json), which CI and `pnpm run build` verify by SHA-256 hash.

### Further reading

| Area              | Where to look                                                                                                                                                                                                                                                             |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Viewer source     | `src/` — React UI, Three.js renderer, camera controls, snapshot codec, and scene definitions                                                                                                                                                                              |
| Scene authoring   | [docs/scene-authoring.md](docs/scene-authoring.md) — Adding scenes, texture alignment, and release validation                                                                                                                                                             |
| Custom kernels    | [custom-kernels/README.md](custom-kernels/README.md) — Research, orbital modeling, validation, and kernel pack releases                                                                                                                                                   |
| Planet art & maps | [docs/planet-art/README.md](docs/planet-art/README.md), [TRAPPIST-1 briefs](docs/planet-art/trappist-1.md), Blender pipelines for [b](tools/planet-art/trappist-1b/README.md) and [c](tools/planet-art/trappist-1c/README.md), and [live preview](docs/planet-preview.md) |
| Image attribution | [assets/README.md](assets/README.md) — Registering new or updated images and regenerating [CREDITS.md](CREDITS.md)                                                                                                                                                        |
| End-to-end tests  | [e2e/README.md](e2e/README.md) — Playwright test suites and updating visual regression snapshots                                                                                                                                                                          |

## Data & credits

- **NAIF Generic Kernels:** The Sol scene ships unmodified kernels from NASA's Navigation and Ancillary Information Facility (`naif0012.tls`, `pck00011.tpc`, `de432s.bsp`) under `public/static/kernels/naif/`, redistributed in accordance with [NAIF's rules](https://naif.jpl.nasa.gov/naif/rules.html).
- **TRAPPIST-1 kernels:** Validated custom kernel pack under `public/static/kernels/trappist-1/`; see [the TRAPPIST-1 release notes](custom-kernels/trappist-1/release.md) for sources, checksums, and coverage.
- **Image credits:** Full attribution for textures, icons, and artwork is maintained in [CREDITS.md](CREDITS.md) (generated from [assets/attribution.json](assets/attribution.json)).
