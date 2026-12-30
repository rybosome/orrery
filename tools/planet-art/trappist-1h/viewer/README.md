# The Missing Rim in Orrery

[Art direction](../../../../docs/planet-art/trappist-1h/README.md) · [Map generation](../README.md) · [Planet preview](../../../../docs/planet-preview.md) · [System guide](../../../../custom-kernels/trappist-1/README.md)

Run from the repository root with Node 22. Use the same `work` directory as the [map build](../README.md) or create one with `work="$(mktemp -d)"`. The scripts use Playwright Chromium with SwiftShader by default. On a compatible Mac, export `BACKEND=metal` to require Metal.

```sh
pnpm install --frozen-lockfile
pnpm exec playwright install chromium
viewer=tools/planet-art/trappist-1h/viewer
pnpm build
node "$viewer/scene.mjs" "$work/scene"
node "$viewer/preview.mjs" "$work/material"
```

## Compare with the studies

[Preview](preview.mjs) drives the actual body camera and checks texture responses against the asset manifest. It compares light and camera vectors with the [Cycles stations](../blend/views.json). For a shorter run pass a list and width, for example `matched,full,window,region,approach,thumb 1024`. The default width is 1536. Near the poles the orbit control needs a 0.0001° shift.

The matched observer is 4.3 radii away at 52.32373589° W. Look for the younger eastern cut, two unequal northern outcrops and narrow western glints. The shifted window covers M1d’s 114 × 76 pixel rectangle starting at (211, 587). The regional and approach cameras instead face the middle hollow from above. The material uses only the global maps, so these views reveal the sampling limit. Compare `thumb` and `thumbFull` at a disk diameter of 150 pixels. The `linear` control skips postprocessing while retaining sRGB output.

## Test the built scene

[Scene](scene.mjs) regenerates the startup PNGs with the [app decoder](../../../../scripts/planet-mips.mjs), checks the built files, serves the build on loopback and focuses h from Guides. A fresh context opens the system guide’s saved view. The script checks the camera, clock, restored pixels, inspector text and timing link. It holds all three full maps for the first draw, releases color alone and follows each channel through the final fade. The [WebGL observer](probe.mjs) records upload sizes and uniforms including tint `#cee5ff`, normal scale 1.75 and twilight from −0.015 to +0.10.

Inspect `scene.json` and the saved frames. The complete run also exercises playback, scale changes, a 2 GB memory hint, a failed normal request, disabled postprocessing and three closer cameras. Append `quick` for the focus and staged restoration checks. To check a published copy of the same build, set `ORRERY_PREVIEW` to its HTTPS origin.

The 4096-wide color map and 2048-wide normal and roughness maps total 4,707,563 bytes. Three 512 × 256 startup PNGs add 604,143 bytes on a cold saved view. Full RGBA8 mip pyramids and retained previews need about 66 MiB, excluding CPU copies and driver overhead. Each equatorial color texel spans about 7.4 km. Avoid reading the local fork or exact frost extent from that scale.
