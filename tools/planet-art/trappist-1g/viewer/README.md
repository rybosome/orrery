# The Comb in the browser

[Art direction](../../../../docs/planet-art/trappist-1g/README.md) · [Map generation](../README.md) · [Interactive preview](../../../../docs/planet-preview.md#inspect-the-comb) · [Scene and saved views](../../../../custom-kernels/trappist-1/README.md)

Use Node 22 and Playwright Chromium from the repository root. The scripts default to SwiftShader. On a compatible Mac, export `BACKEND=metal` to require Metal and check the active renderer. Save the reports and PNGs outside the checkout.

```sh
pnpm install --frozen-lockfile
pnpm exec playwright install chromium
viewer=tools/planet-art/trappist-1g/viewer
work="$(mktemp -d)"
pnpm build
node "$viewer/scene.mjs" "$work/scene"
node "$viewer/preview.mjs" "$work/material"
```

## Match the art studies

[preview.mjs](preview.mjs) starts the planet preview. It compares all three texture responses with the asset manifest and checks the camera and light vectors. For a subset of the [camera stations](../views.json), pass a list and width after the directory, such as `matched,full,window,region,edge 1024`. The default width is 1536 pixels.

Compare `matched.png` with C3b. The star is 52° to the right of the observer. In `full.png`, follow the divide into the diminishing summits. The upper snowfield should stay quiet. The `window` camera samples the same 420 × 280 pixel region of C3b at the requested output resolution. Compare that view with the hook and ice fan in R1. Check the ice margin under low light in `edgeLow.png` against L1. The extra `linear` control bypasses postprocessing and retains sRGB output. See `preview.json` for actual capture settings.

## Verify the scene and share link

[scene.mjs](scene.mjs) checks the built files and reproduces each startup map from its source. It serves `dist` on loopback, selects g in **Guides → Focus** and opens the system guide’s saved view in a new browser context. It compares the camera, time and disk pixels and checks the **Field guide** entry. The observer starts at 50.91032° W. The surface tint is `#c6e5ff` and normal scale is 2.

The script holds back all three full maps for the first draw, releases color alone and checks that all three channels finish fading in. It also exercises playback, system scale, a 2 GB device-memory hint, a failed full normal request, disabled postprocessing and three closer approaches. Inspect the PNGs and `scene.json`. Append `quick` for just the focus, playback, system, inspector and staged restoration tests. To run on an accessible HTTPS deployment of the same build, set `ORRERY_PREVIEW` to its origin. The browser starts without login cookies.

## Loading cost

The 4096-wide color map and 2048-wide normal and roughness maps total 2,721,807 bytes. Opening a cold saved view on g adds three 512 × 256 startup PNGs totaling 435,656 bytes. That brings the transfer for g to 3,157,463 bytes. The color filter decodes sRGB before averaging. Both other maps store linear values.

Opening the scene on b can fetch all three full g maps before focus changes. The 2 GB hint still allows full detail in a restored view. Allow about 66 MiB for RGBA8 textures with complete mip pyramids and retained previews, excluding CPU copies and driver overhead. Each equatorial color texel spans about 11 km. At close range, compare the finer features in Cycles with what remains on the browser’s 96 × 48 sphere.
