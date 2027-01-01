# Uranus rings · Following Epsilon

[Approved M illustrations](../../../../docs/planet-art/uranus/rings/README.md) · [Material and orbit](M.json) · [Cameras](studio/views.json) · [Rebuild the Cycles studio](studio/README.md) · [Source credits](../../../../CREDITS.md#uranus-ring-model)

The v01 artwork keeps M’s foreground and the C22b atmosphere. [UranusRings.ts](../../../../src/scene/UranusRings.ts) supplies both viewers with the time, camera and physical solar size. The [shared optical profile](../../../../src/scene/uranusRings.glsl) runs once on the transparent carrier and also supplies the cast shadow on the oblate globe. All verification commands run at the repository root with the locked project dependencies installed.

## Reconstruct the radial profile

```sh
node tools/planet-art/uranus/rings/profile.mjs
```

[Four measured cuts](pps.json) preserve the fourth column of the NASA PDS Voyager 2 PPS 1 km tables, increasing in radius. They come from [VG_2801/EASYDATA/KM001](https://pds-rings.seti.org/holdings/volumes/VG_28xx/VG_2801/EASYDATA/KM001/) on 24 January 1986. For a source audit, pass the directory containing the four original .TAB files to [profile.mjs](profile.mjs). It checks the file digests, centers and measurements. The default offline run prints the opaque widths, reconstructs the 32 pairs and checks both the Blender inputs and the GLSL constants.

| Archive file | Selected centers, km | Opaque width, km | Role                            |
| ------------ | -------------------: | ---------------: | ------------------------------- |
| PU1P01EE     |        50,737–50,759 |            17.33 | Narrow shape                    |
| PU1P01EI     |        50,856–50,886 |            21.77 | Check                           |
| PU2P01EI     |        50,966–51,006 |            28.10 | Check with three saturated bins |
| PU2P01EE     |        51,488–51,581 |            36.46 | Broad shape                     |

Edges were chosen by eye to about one sample. The 264 nm measurements constrain relative structure. Integrate the fractional overlap with 32 equal-width bins and normalize each endpoint template to unit mean. Interpolate by smoothstep between 23 and 94 km. Mean vertical optical depth is 43 km divided by local width. These are modeling choices. The older PPS radius solution supplies no orbital coordinates.

## Check the viewer

```sh
pnpm exec playwright install chromium --only-shell
node tools/planet-art/uranus/rings/sol.mjs
pnpm planet:preview --body URANUS --level full --no-open --port 47441
```

While that material preview is running, use another terminal for `node tools/planet-art/uranus/compare.mjs 47441`. It checks nine independent weather views and eight M views. The new transit takes the place of the old C22b ring crop at the same pose.

The [Sol check](sol.mjs) starts its own loopback Vite server. A verification-only hook pins the sky animation to 1.25 seconds and makes the existing camera and render call available for the two offset shots and descent. It restores v2 snapshots, with the stationary star field for north150. The five ordinary screenshots exclude the border and control area in the comparison. All seven Sol images allow a peak difference of five channel levels. At 24 fps the 145 samples rotate the camera toward IAU north by 16.597° times (1 − cos(π i / 144)) / 2. The [motion record](sol.json) stores the first row followed by eight reference green values at canvas x = 211 per sample. The limit is two levels. Supply a fresh output directory to sol.mjs to keep all 152 PNGs.

The [browser tests](../../../../e2e/uranus.spec.ts) use the ordinary viewer without the camera hook. They check the change of sign and inner pair at first focus, the restored November portrait, texture requests and research panel. The [unit tests](../../../../src/scene/UranusRings.test.ts) compare six absolute times with independent CSPICE orientations and exercise scale, layers, disposal and off-axis lighting.

## Geometry and light

- Use TDB seconds past J2000, with epoch −440208000 (19 January 1986 at noon TDB). Advance the fitted longitude 307.076° at 1.3632575° per day from the ascending node of the angular-momentum plane on the J2000 equator. Its positive pole points nearly opposite IAU north. Project the resulting direction into IAU_URANUS using the bundled PCK axes. The radial coordinate is a(1−e²)/(1+e cos f), with a = 51,149.279 km and ae = 405.894 km. Width is 58.574 − 38.712 cos f km. The outer excursion reaches 51,603.816 km. Keep the old 51,500 km camera calibration and the larger rendering carrier separate.
- For each bin, take the absolute sines m and s of the observer and solar elevations. For normal depth τ the direct transmission is T = exp(−τ/m). Multiply the phase response by s/(m+s) × [1−exp(−τ(1/m+1/s))] on the sunlit face and s/(m−s) × [T−exp(−τ/s)] on the other. The equal-angle limit there is (τ/m)T. Gains on scattering are 1.65 for Epsilon and 5.825 for the inner strands. Lambda alone has an added forward term.
- Integrate each source and blocked fraction separately against a 0.40-pixel Gaussian in projected radius. For extremely small intervals use midpoint density to avoid cancellation. Near edge-on, the projected weight falls to zero even as the carrier supplies raster samples. Empty gaps transmit the background. No opacity floor or minimum visible width is applied.
- For the eclipse, find the visible solar segment above the stretched oblate horizon. On the globe, project the solar disk onto the radial normal and combine its RMS with the pixel footprint. The grazing approximation uses height when the Sun is nearly in the plane. The angular radius follows 695,700 km divided by physical range. The preview defaults to 2.88 billion km where no range is supplied.
- In the preview compare `clear`, `ringShadow`, `rings` and `all`. With the Sun fixed at +8.008° and the eye at 0°, all should equal ringShadow. With the eye at +12° and the Sun at 0°, the foreground can still block light. The [preview guide](../../../../docs/planet-preview.md#inspect-uranus) gives the controls.

The viewer uses the separate radiance path for the sheet over the existing C22b camera input. The independent [Blender scene](studio/README.md) uses a transparent closure in linear light. Expect a deeper line on bright clouds in Cycles. Finite sampling affects both penumbras. With the adopted gains and exposure, estimated planetshine, ringshine and second scattering each fell below one 8-bit green level in the sampled geometries. They are omitted. Do not infer absolute particle brightness or performance at extreme phase from this model.
