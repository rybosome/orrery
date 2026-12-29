# The Offset in the browser

[Art direction](../../../../docs/planet-art/trappist-1f/README.md) · [Map generation](../README.md) · [Interactive preview](../../../../docs/planet-preview.md#inspect-the-offset) · [Scene and saved views](../../../../custom-kernels/trappist-1/README.md)

Use Node 22 with the locked dependencies and Playwright Chromium. Run from the repository root with output outside the checkout. The scripts use SwiftShader by default. On a compatible Mac export `BACKEND=metal` to require GPU rendering and check the active renderer.

```sh
pnpm install --frozen-lockfile
pnpm exec playwright install chromium
viewer=tools/planet-art/trappist-1f/viewer
work="$(mktemp -d)"
pnpm build
node "$viewer/scene.mjs" "$work/scene"
node "$viewer/preview.mjs" "$work/material"
```

## Compare the globe and the step

[preview.mjs](preview.mjs) launches the real material preview, checks the three texture responses against the asset manifest and verifies each camera and light vector. It saves PNGs and a `preview.json` report. For a subset, pass a comma-separated list of [views](../views.json) and a pixel width after the directory, for example `matched,full,grazing,region,far 1024`. The extra `linear` control bypasses postprocessing but still uses sRGB output.

Set the matched Cycles and browser images beside O2c. Follow the dark band across the disk. In full light, both bends should remain clear. In the regional view, check the two plates and the taper of the white crescent. The browser uses only global maps. At close approach it loses some of the finer cuts visible in the Cycles surveys.

## Check the live scene

[scene.mjs](scene.mjs) checks the built textures and regenerates their startup maps. It serves `dist` on loopback, selects f via **Guides → Focus**, checks the real WebGL uniforms and compares the disk to the saved view in the system guide. The observer starts at 52.145916° W. The star is on the right, 52° from the observer. Tint `#badbff` balances the warm light and the normal scale is 2.

The script holds back all three full maps, releases color first and checks that each channel finishes fading in. It also checks playback, system scale, a 2 GB device-memory hint, a failed normal request, a view without postprocessing and a close approach. Review the images and `scene.json`. Append `quick` to stop after the focus, playback, system and staged startup checks. To repeat those checks on an accessible HTTPS deployment of the same build, set `ORRERY_PREVIEW` to its origin. This starts a fresh browser without login cookies.

## Loading cost

The 4096-wide color map and 2048-wide normal and roughness maps total 1,792,364 bytes. Starting directly on f adds three 512 × 256 PNGs totaling 386,783 bytes. A cold load in that view transfers 2,179,147 bytes for f. Only color uses the sRGB transfer function. The other channels average linear values.

When the scene opens on b, the shared loader requests f’s three full maps before the user selects f. The 2 GB hint still allows full detail in a restored view. Allow about 66 MiB for RGBA8 textures with complete mip pyramids and retained previews. This estimate excludes CPU copies and driver overhead. The separate startup-image generation process peaked at 438 MiB on Node 22.17.0 during production review.
