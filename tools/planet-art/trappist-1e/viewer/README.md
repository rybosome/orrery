# The Breakwater in the running viewer

[Authoring guide](../README.md) · [Approved references and comparisons](../../../../docs/planet-art/trappist-1e/README.md) · [Planet preview](../../../../docs/planet-preview.md) · [Saved views](../../../../custom-kernels/trappist-1/README.md)

## Check the production build

Use Node 22 and the locked dependencies. Write the captures to an external folder. From the repository root run

```sh
pnpm install --frozen-lockfile
pnpm exec playwright install chromium
pnpm build
out="$HOME/OrreryArt/breakwater-viewer"
node tools/planet-art/trappist-1e/viewer/scene.mjs "$out/software"
```

On an Apple GPU, also run

```sh
BACKEND=metal node tools/planet-art/trappist-1e/viewer/scene.mjs "$out/metal"
```

[scene.mjs](scene.mjs) serves dist on loopback and opens fresh browser contexts. [probe.mjs](probe.mjs) observes the real WebGL uniforms, uploads and camera without changing the app. [handlers.mjs](handlers.mjs) reads share links and compares display pixels. Each run writes PNG files, a scene.json report and local share paths. The script verifies that the public files match the build and that only the eight global fields have 512 × 256 startup mips. It checks the initial view on b, moves to e, restores a new link, restores all three documented snapshot cameras, and opens the strait. It also holds back one full-size field, blocks the water mask in a separate run, simulates 2 GB device memory and captures the view without postprocessing.

At 52° phase, look for the triangular point, an island chain curving away to the north, two detached islands and a separate southern coastline. The low-resolution preview should be softer with the same coastline. Holding one field must leave the complete preview visible. Open the strait to resolve the split ice tongue. In the [material preview](../../../../docs/planet-preview.md), check water coverage, individual decks, incident shadows and bare color. A 31-angle review of the original shader found no raw reflections above three display codes in 2,312,408 samples with zero water coverage or a blocked path. Postprocessing can spread light beyond that mask.

## Loading and color

[wetMaps.ts](../../../../src/scene/wetMaps.ts) binds complete groups by sampler name. At startup only e’s previews are needed, and they wait until the first frame when b is the initial focus. While focused, request the full globe at 128 projected pixels and release it below 88. Request the survey at 1,230 pixels and release below 960. Losing focus releases both detail groups. Constrained devices reporting at most 2 GB retain previews. The standalone material view asks for the whole set immediately and reports incomplete groups.

| Stage                | Transfer bytes | Estimated texture bytes with mip chains |
| -------------------- | -------------: | --------------------------------------: |
| Eight startup images |        830,280 |                               5,592,416 |
| Eight global maps    |      9,292,808 |                             290,805,088 |
| Six regional maps    |      3,481,747 |                             134,217,720 |
| All resident         |     13,604,835 |                             430,615,224 |

RGBA8 estimates exclude CPU copies, driver allocations, other worlds and framebuffers. The 4K globe keeps roughness and low-cloud normals at 2K. A 2K square strait improves the local view without the roughly 900 MB peak of the trial 4K inset configuration. Fourfold anisotropy is enabled. Only albedo is sRGB. The height channels encode 0.5–4 km and 5–15 km. The [shader](../../../../src/scene/wet.glsl) computes two paths through the weather and a single rough water reflection. The scene uses the existing warm source with linear white-balance factors 1, 1.54 and 2.32. The animated stellar direction comes from the SPICE scene. The weather stays in the body frame.

At the approved settings an M4 Pro test of the isolated body, postprocessing and synchronous readback took medians of 2.7 ms at 1280 × 900 focus and 3.6 ms at 1260 × 840 over the strait. The corresponding software measurements were about 285 and 598 ms. These are warmed single-body measurements. The closest approaches lose terrain silhouettes and the lowest clouds appear flatter than in Cycles.

## Regression checks

```sh
pnpm exec vitest run src/scene/wetMaps.test.ts src/scenes/trappist1e.test.ts
pnpm exec playwright test e2e/trappist-1-scene.spec.ts e2e/selection-research.spec.ts e2e/planet-preview.spec.ts --workers=1
```

The [hosted verification](../../../../scripts/check-hosted-routes.mjs) checks the three saved routes and compares all fourteen full maps and eight generated previews against their build bytes. Use a free Playwright port for local checks. The default development server can be reused across worktrees.
