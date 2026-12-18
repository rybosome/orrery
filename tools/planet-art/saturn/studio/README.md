# Saturn in Cycles

[Saturn v06](../../../../docs/planet-art/saturn/README.md) · [Production tools](../README.md) · [Editing controls](START.md)

The [scene builder](build.py) creates a packed Blender project with three native shader groups, 38 camera markers and a finite Sun. It needs the [cloud masters](../fields/README.md) and [radial master](../rings/README.md) during assembly. The saved scene can be moved and rendered independently with Python auto-execution disabled.

## Assemble and check

Use Python 3.12 with the [field dependencies](../fields/requirements.txt), FFmpeg on PATH and Blender 5.3.1. Set `BLENDER` to the executable if it is outside PATH. From the repository root, keep the same `work`, `py` and `tool` variables as in the [release instructions](../README.md). Choose a new external directory for each assembly. All Blender commands run in independent background processes with factory settings.

```sh
"$py" -B "$tool/studio/test_pipeline.py"
"$py" -B "$tool/studio/rebuild.py" --fields "$work/fields" --rings "$work/rings" --out "$work/studio" --all
"$py" -B "$tool/studio/checks/exchange.py" --fields "$work/fields" --rings "$work/rings" --out "$work/exchange"
```

- `--all` renders the full set and the two longer exposures. Omit it to render just the northern portrait, unlit side and small `glance` view. Use `--scene-only` to assemble, reopen and audit without rendering.
- `--threads` sets the Cycles thread count. The default is eight. The CPU reference used an Apple M4 Pro. Different render kernels and architectures may produce slightly different floating-point results.
- `--strict` fails on any difference from the [approved SHA-256 values](cycles.json). Image hashes cover row-major, interleaved RGB in little-endian uint16 for PNG and float32 for EXR. This excludes metadata such as timestamps. Each run checks the reopened renders against the fresh assembly, even without this flag.

The [batch order](build.py) preserves the v06 render sequence independently of the camera timeline. Cycles retains data between renders. Moving the two 128-sample thumbnails earlier in the same process changed the sampling pattern on several 32-sample cameras. Keep the original order when comparing decoded hashes.

The output contains `Saturn.blend`, `audit.json` and `inputs.json`. Rendered runs add `cycles/` for Standard sRGB PNGs, `linear/` for scene-linear EXRs, `shadow/` for the solar edge test and `verification.json` for comparisons. The full run reopens the portrait, unlit face, crescent, NAC crop, edge-on view and glance. The [reopen script](checks/unpack.py) reads only the blend to check the cameras, drivers, units, transforms, oblate figure and texture packing. The external [verification script](checks/verify.py) checks those packed values against the three original inputs.

After the [calibrated browser capture](../capture.cjs), compare the full batch without rerendering. Supply the folder containing the 38 calibrated PNGs. The command refreshes `verification.json` in the studio output.

```sh
"$py" -B "$tool/studio/checks/verify.py" "$work/studio" --web "$work/viewer/calibrated"
```

Each comparison decodes the browser's sRGB response and uses raw EXR radiance. The report includes summed RGB ratios across the frame and absolute channel differences wherever either render exceeds 0.001. The median absolute difference in summed green across the v06 set was 0.123% relative to Cycles. The largest was 2.862% at the faint PIA12590 station. The 155° sliver retains local differences near the limb. The 99th percentile of absolute channel error there was 0.109. The review PNG at full phase clips 2,322 pixels. The EXR retains the highlight detail.

## Edit the studio

Open `Saturn.blend` and press **F12** for the northern portrait. The solid viewport shows the geometric annulus. Rendered mode reveals its gaps. Set the timeline to a whole frame to change camera and Sun. Match the output dimensions to the end of the camera name. The first 31 views use the [B2 register](../../../../docs/planet-art/saturn/benchmark/stations.json) with the original fourteen comparisons first. The [remaining seven](additional.json) include the opposite pole, seam, alternate meridian, two unlit detector views, farewell crescent and the second NAC registration.

Select the globe, sheet or upper shell and open its group in the Shader Editor. Controls include deck contrast, haze, limb tint, phase, depth calibration, direct and returned light. The lamp energy and normalization in [materials.py](materials.py) are paired. Moving the Sun changes both shadow directions. The [rig](scene.py) uses +Z north, +X zero longitude and +Y east in IAU_SATURN. One unit represents 6,026.8 km. Camera latitude is planetocentric. The gradient of the oblate figure supplies planetographic latitude for the 29 August 2025 OPAL rotation A weather. That weather stays fixed as the lighting changes.

The two 8192 × 4096 PNGs supply pigment and optics. An oblate shell integrates one tangent column outside the one-bar limb. The sheet indexes the true radial distance at each hit. Its 375 × 200 float EXR stores 75,000 one-kilometre bins from 66,500 km to just below 141,500 km. The independent resolution varies with source coverage. RGB stores particle response and the fourth channel stores normal optical depth. The shader evaluates angular transmission before integration over camera samples. Cycles accumulates slab light and transmitted background in ray order. The two thumbnails use 128 samples per pixel and the other frames use 32. Display gain is 1.185.

## Independent lighting checks

**Penumbra.** Direct sunlight on the globe travels through the ring on Cycles shadow rays. For Saturn's shadow on the sheet, the production material estimates the visible fraction of the solar disc at the oblate tangent. The [edge test](checks/penumbra.py) replaces both materials in memory, hides the haze and traces the finite Sun onto a plain sheet at 256 samples per pixel. At 1.78 equatorial radii and a focal length of 120,000 px, the original 10–90% widths were 10.63 px analytically and 10.60 px traced. On the opposite face they were 18.40 and 18.38 px. The median edge offsets were smaller than 0.074 px.

**Indirect light.** The [exposure check](checks/exposure.py) raises PIA07559 by 4.8 stops and PIA12590 by 6 stops. It disables both returns in a second render at each geometry. At v06, enabling the returns increased summed linear green by 1.71% and 5.93% respectively. Inspect the `exposed/` and `disabled/` pairs and `exchange.json` from the full batch.

**Quadrature.** The [independent calculation](checks/exchange.py) integrates one exchange of directional light. It uses 32,768 scrambled Sobol samples per configuration, includes the source's projected solid angle and rejects hidden patches. Ring samples use the area Jacobian in radius and azimuth. Planet samples use the oblate area Jacobian and a zonal mean of weather reflectance. The fitted scalar coefficients come from earlier development grids. With those coefficients held fixed, 384 withheld configurations per direction using the final masters gave RMS errors of 0.000264 for ringshine and 0.001718 for Saturnshine before tint or exposure. The CSV tables retain the integrated response, B2 approximation and fitted response. These are synthetic tests with shared local scattering laws. They constrain the strength and location of returned light. Nearby patches at shallow opening remain the most sensitive to the approximation.
