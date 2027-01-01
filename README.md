# Orrery

Orrery is an interactive 3D planetary-system viewer that runs real [SPICE](https://naif.jpl.nasa.gov/naif/toolkit.html) ephemeris calculations directly in the browser. Powered by [`tspice`](https://github.com/rybosome/tspice) (a TypeScript/WebAssembly wrapper for NASA's SPICE toolkit), Three.js, and React, it renders real orbital geometry while clearly separating measured observations from modeling assumptions and artistic interpretation.

[Explore Sol (our system)](https://orrery.ryboso.me/sol) · [Explore TRAPPIST-1](https://orrery.ryboso.me/trappist-1) · [Explore Kepler-47](https://orrery.ryboso.me/kepler-47)

![Earth and Sun in Orrery](public/orrery-earth-lighting.png)

## Scenes

- **Sol (`/sol`)** — The Sun, eight planets, and Earth's Moon from 1950 to 2050 UTC, computed from unmodified NASA NAIF generic kernels.
- **TRAPPIST-1 (`/trappist-1`)** — The nearby ultra-cool dwarf star and its seven rocky exoplanets from 2015 to 2019 UTC, driven by a custom eight-body SPICE kernel pack fit to transit-timing observations (Agol et al. 2021). Select a body and choose **+ → Field guide** to explore the telescope measurements, orbital and spin assumptions, and artistic interpretations such as _The Drowned Ring_ on b, _The Crossing_ on c, [_The Cleft_](docs/planet-art/trappist-1d/README.md) on d, [_The Breakwater_](docs/planet-art/trappist-1e/README.md) on e, [_The Offset_](docs/planet-art/trappist-1f/README.md) on f, [_The Comb_](docs/planet-art/trappist-1g/README.md) on g and [_The Missing Rim_](docs/planet-art/trappist-1h/README.md) on h. See [What we know about TRAPPIST-1](custom-kernels/trappist-1/README.md).
- **Kepler-47 (`/kepler-47`)** — Three planets orbit two stars that eclipse each other every 7½ days. Follow b, d and c during the Kepler observations from 2009 to 2013. See [the five-body model](custom-kernels/kepler-47/README.md) and [the planets’ imagined weather](docs/planet-art/kepler-47.md).

In any scene, click or tap any body to focus it and inspect live SPICE state vectors and physical properties. Expand **Controls** to scrub or play time, toggle orbit paths, labels, or reference axes, switch between `planetary` (true-to-scale) and `solar` (system-wide) presets, or generate a shareable snapshot link under **Controls → System**. Press `?` in the viewer for full camera controls and keyboard shortcuts.

Open [**Controls → Atlas**](docs/star-atlas.md) to explore the solar neighborhood and zoom out to the Milky Way. Select a system on the map or its orange diamond in the sky to open the same system card. Choose **Travel** to visit another system. The [atlas notes](docs/star-atlas.md#sources-and-adaptations) cover projection, catalog sampling, image credits and licenses.

### System survey

Choose **System survey** on the TRAPPIST-1 or Kepler-47 card. The survey opens on **Overview** without changing your location.

Read **Observations** for what astronomers measured, **Reconstruction** for how Orrery calculates the orbits and **Interpretation** for how the evidence informs the worlds you see. Choose a time window to see how many transit midpoints in the model fall within that interval of the measurements.

![The TRAPPIST-1 survey showing how many modeled transits fell within one minute of the measured times](docs/system-survey.png)

**Observed** pairs the full transit record with a close-up of one sequence. **Modeled** shows how gravity shifts transit times in TRAPPIST-1 and why crossings vary in length in Kepler-47. In **Imagined**, compare the planets at their relative sizes or choose **Equal size** to inspect the details. Select a portrait to open its **Field guide** entry with sources and artwork notes.

When inspecting a planet in either system or the star in TRAPPIST-1, choose **+ → Field guide** to open its entry directly. In Sol, the inspector shows data only. Find imagery dates and credits in **Help → Sources & credits**.

### Jupiter’s weather

![Jupiter in Sol with a terracotta Great Red Spot and a folded cloud wake](docs/jupiter.png)

Open **Controls → Guides → Focus → Jupiter**. The same June 2019 weather rotates through every date in the simulation. The Spot may be on the far side. See the [observations, approved view and comparison](docs/planet-art/jupiter/README.md) and the [rebuildable Blender and map pipeline](tools/planet-art/jupiter/README.md). Hubble OPAL data courtesy of NASA, ESA, A. A. Simon, M. H. Wong, the OPAL team and STScI/MAST.

### Saturn through the rings

![Saturn in Sol, seen from the north in sunlight](docs/saturn.png)

Choose **Controls → Guides → Focus → Saturn**. Pause the clock and orbit through the ring plane. Watch the C ring slide across the cloud bands while its shadow stays fixed. The weather represents 29 August 2025. Sunlight follows the simulation date. [How the artwork was made](docs/planet-art/saturn/README.md) · [Rebuild the fields and Blender scene](tools/planet-art/saturn/README.md) · [Hubble OPAL and Cassini credits](CREDITS.md)

### Uranus in northern spring

![Uranus with pale northern haze and fine rings in Sol](docs/planet-art/uranus/rings/nov.png)

Choose **Controls → Guides → Focus → Uranus**. The initial view faces south. [Follow Epsilon](docs/planet-art/uranus/rings/README.md) from a faint reflection on the left to a dark arc against the Milky Way. Set the clock to November 10, 2022 and refocus to see the pale northern haze. Two wisps sit close to its edge. [Observations and approved views](docs/planet-art/uranus/README.md) · [Rebuild the maps and Blender scene](tools/planet-art/uranus/README.md) · [Hubble OPAL and ring credits](CREDITS.md)

### Neptune’s southern streamer

![Neptune in Sol with a line of bright cloud curving under the Great Dark Spot](docs/planet-art/neptune/sol.png)

Choose **Controls → Guides → Focus → Neptune**. Look for a broken white line along the Great Dark Spot. Turn to the opposite hemisphere to find a shorter streak above a faint southern oval. This portrait follows Voyager 2 observations from 14 August 1989. The same weather rotates with Neptune throughout the simulation. [Find the storm in Sol](docs/planet-art/neptune/README.md#repeat-the-portrait) · [Rebuild the maps and Blender scene](tools/planet-art/neptune/README.md) · [Voyager 2 and color credits](CREDITS.md)

### Comparing distances

Open [Sol](https://orrery.ryboso.me/sol) and [TRAPPIST-1](https://orrery.ryboso.me/trappist-1) at the same window size. Earth and b share a 50° lens and a 30,000 km field across the shorter dimension at the planet’s center. Both stars and planets are at true size. The zoom slider uses the same logarithmic range in both systems.

- **Guides → Face the star** frames the focused body with its star at the current time. **Surface** returns to the detailed views of b, c, d and e.
- Turn on **Guides → Scale bar at focus** to measure distances at the camera target in kilometers and light travel time.

## Running locally

Requires Node.js 22+ and `pnpm` (pinned via `packageManager` in `package.json`).

```sh
pnpm install
pnpm run dev
```

`pnpm install` automatically syncs the `tspice` WebAssembly backend into `public/static/backend-wasm/`. The local dev server opens `/sol` by default and also serves `/trappist-1` and `/kepler-47`.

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

| Area              | Where to look                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Viewer source     | `src/` — React UI, Three.js renderer, camera controls, snapshot codec, and scene definitions                                                                                                                                                                                                                                                                                                                                                                                              |
| Scene authoring   | [docs/scene-authoring.md](docs/scene-authoring.md) — Adding scenes, texture alignment, and release validation                                                                                                                                                                                                                                                                                                                                                                             |
| Custom kernels    | [custom-kernels/README.md](custom-kernels/README.md) — Research, orbital modeling, validation, and kernel pack releases                                                                                                                                                                                                                                                                                                                                                                   |
| Planet art & maps | [Workflow](docs/planet-art/README.md), [TRAPPIST-1 briefs](docs/planet-art/trappist-1.md), Blender pipelines for [b](tools/planet-art/trappist-1b/README.md), [c](tools/planet-art/trappist-1c/README.md), [d](tools/planet-art/trappist-1d/README.md), [e](tools/planet-art/trappist-1e/README.md), [f](tools/planet-art/trappist-1f/README.md), [g](tools/planet-art/trappist-1g/README.md) and [h](tools/planet-art/trappist-1h/README.md), and [live preview](docs/planet-preview.md) |
| Image attribution | [assets/README.md](assets/README.md) — Registering new or updated images and regenerating [CREDITS.md](CREDITS.md)                                                                                                                                                                                                                                                                                                                                                                        |
| End-to-end tests  | [e2e/README.md](e2e/README.md) — Playwright test suites and updating visual regression snapshots                                                                                                                                                                                                                                                                                                                                                                                          |

## Data & credits

- **NAIF Generic Kernels:** The Sol scene ships unmodified kernels from NASA's Navigation and Ancillary Information Facility (`naif0012.tls`, `pck00011.tpc`, `de432s.bsp`) under `public/static/kernels/naif/`, redistributed in accordance with [NAIF's rules](https://naif.jpl.nasa.gov/naif/rules.html).
- **Kepler-47 kernels** — See the [model and validation notes](custom-kernels/kepler-47/README.md) for the five-body fit and its limits.
- **TRAPPIST-1 kernels:** Validated custom kernel pack under `public/static/kernels/trappist-1/`; see [the TRAPPIST-1 release notes](custom-kernels/trappist-1/release.md) for sources, checksums, and coverage.
- **Image credits:** Full attribution for textures, icons, and artwork is maintained in [CREDITS.md](CREDITS.md) (generated from [assets/attribution.json](assets/attribution.json)).
