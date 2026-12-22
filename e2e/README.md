# Orrery e2e (Playwright)

This folder contains Playwright tests, including visual regression (golden screenshot) tests.

## Run e2e locally

From repo root:

```sh
pnpm test:e2e
```

To open the interactive Playwright UI:

```sh
pnpm e2e:ui
```

## CI shards

CI runs four jobs with one Chromium worker each. The `kepler-47` and `trappist-1` jobs take their respective prefixed specs. The `shared` job covers the atlas, selection research and star postprocessing. The `sol` job takes everything else, so new files run automatically. All jobs use the same screenshot baselines and retain separate failure artifacts.

To run one shard or verify that every test is collected exactly once across the four jobs, run

```sh
ORRERY_E2E_SHARD=kepler-47 pnpm run e2e
node scripts/check-e2e-shards.mjs
```

Leave `ORRERY_E2E_SHARD` unset to run the entire suite locally.

## Update golden images

From repo root:

```sh
pnpm e2e --update-snapshots
```

Snapshots are stored alongside each spec in `*-snapshots/` directories.

## Notes for appearance iteration (Phase 0)

- Sun appearance screenshots use `/?e2e=1` (optionally with `&et=<number>`,
  `&sunPostprocessMode=...`, `&sunToneMap=...`) and a small e2e-only API exposed on
  `window.__tspice_viewer__e2e`:
  - `setCameraPreset('sun-close' | 'sun-medium' | 'sun-far')`
  - `lockDeterministicLighting()`
  - `renderNTimes(n)` (force N renders for texture upload flush)
  - `samplePerfCounters()` / `getLastPerfCounters()`

These APIs are only installed in e2e mode and should not affect runtime visuals.

## Hosted routes before the Sol migration

On November 22, 2026, the production site opened the viewer at `/`. Both
`/<v1 payload>` and `/s/<v1 payload>` restored the same Mars fixture on fresh
navigation, with the original path still in the address bar. Opening `/sol`
directly served the viewer and showed the invalid shared snapshot notice.
These observations establish the baseline for the scene-prefixed route rollout.
