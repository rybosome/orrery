# Jupiter studio · v05

Use the [cloud fields](../fields/README.md) to rebuild a packed, editable Cycles globe. The [approved images](../../../../docs/planet-art/jupiter/approved/) enter the comparison step only. The full build generates 28 camera stations and 18 distant phase measurements from the checkout's SPICE kernels. No large project files or captures belong in Git.

## Assemble, reopen and measure

Run from the Orrery checkout root with the external `work` directory and `py` interpreter used for the field bake. The studio adds SpiceyPy. Use Python 3.12, FFmpeg on PATH and Blender 5.3.1 on CPU. Allow another 1.5 GB outside the checkout for the packed scene and review frames.

```sh
tool=tools/planet-art/jupiter/studio
out="$work/studio"
"$py" -m pip install -r "$tool/requirements.txt"
"$py" -B "$tool/test_pipeline.py"
"$py" -B "$tool/rebuild.py" --fields "$work/fields" --out "$out" --all
```

- Set `BLENDER` or pass `--blender` if the executable is outside PATH. Set `--threads` for the render budget. Omit `--all` to render only the matched disk, wake, crescent and hook. Use a fresh output directory for each run.
- [Rebuild](rebuild.py) launches two factory-startup background processes with script auto-execution disabled. The [second pass](reopen.py) reads the saved scene, checks six packed images and 28 markers, and renders four stations without running assembly code.
- `verification.json` compares little-endian RGB48 hashes against the [approved v05 reference](cycles.json). It also reports the largest per-channel change after reopening. `--strict` requires exact RGB48 equality. Tiny floating-point changes can affect the last bits even on the reference CPU. If the original v05 renders are available, add `--reference /absolute/path/to/cycles` for direct per-sample differences. The reference folder must match the frozen hashes.
- [Tests](test_pipeline.py) exercise the route round trip, benchmark meridian, angular pixel scale, fixed solar alignment and calibration fits without requiring Blender or the field masters.

## Edit the scene

Open `Jupiter.blend`. Frame 1 is the 1500 × 1500 approved framing. Frame 2 is the off-axis 1080 × 465 wake. Set the output dimensions to the current camera's **Output pixels** when changing frames. The station register is embedded as a Blender text block. The marker sequence switches views of one static cloud state.

In the Shader Editor select the globe and use Home to see all node frames. The atmosphere uses global 8192 × 4096 color and optical data and two feathered 4096 × 2048 surveys. Disable either inset with its **Enable** socket. Setting the haze value to zero removes extinction and in-scatter. Keep the Standard display transform for measurements. The emission output carries reflected radiance computed by the nodes. An additional lamp would double-count incident light.

[Assembly](studio.py) keys the incident direction, phase residual and crescent falloff together. Moving the Blender camera by hand changes local paths but leaves the keyed disk correction unchanged. For a new calibrated station, edit [the station list](routes.py) and rebuild. Change the circulation controls in the field source and rebake to change the weather.

## Capture the ordinary app and body preview

Use the checkout's Node and pnpm versions and installed dependencies. Install Playwright Chromium once via `pnpm exec playwright install chromium --only-shell`. Start the two servers from the checkout root in separate terminals.

```sh
pnpm build
pnpm preview --host 127.0.0.1 --port 4370 --strictPort
```

```sh
node scripts/planet-preview.mjs --body JUPITER --level full --port 4373 --no-open
```

With both servers running, use the shell that ran the studio build.

```sh
node "$tool/capture.cjs" "$out" app all
node "$tool/capture.cjs" "$out" focus all
node "$tool/capture.cjs" "$out" preview all
node "$tool/capture.cjs" "$out" preview phot
"$py" -B "$tool/proof.py" "$out"
"$py" -B "$tool/photometry.py" "$out"
```

[Capture](capture.cjs) uses ANGLE Metal on macOS and SwiftShader elsewhere. Override `ANGLE`, `APP_PORT` or `PREV_PORT` as needed. The ordinary app uses restored Sol links, with normal loading and postprocessing. The camera register preserves the v05 snapshot fields, including a disabled legacy distance guide. Four views round-trip through the share UI. The desktop and phone-sized focus frames use the Guides selector at ET zero. The preview also captures isolated layers and fixed-Sun controls. Replace `all` with station names such as `matched wake` for a short app or preview sequence.

Compare the originals in `viewer/`, framing-matched crops in `app/`, and unmodified camera renders in `preview/` and `cycles/`. The viewer's 30° minimum field requires a taller camera buffer and a central crop. The wake's offset rounds by a quarter pixel on each axis in the viewer. The 160 px glance and 6× off-axis tracking details are preview and Cycles stations only.

[Proof](proof.py) writes contact sheets, linear-light thumbnails, a matched-region comparison and a decoded RGB report against the [81 approved Metal captures](preview.json). Add `--strict` to require every preview digest. The original reference used Chromium 145 on an Apple M4 Pro. For other drivers inspect the numeric comparisons and native crops. [Photometry](photometry.py) measures the fixed angular patch near 53.7° E, 17.4° S planetographic, independently from the disk integration. The files called `-linear.png` bypass the shipped response and still have sRGB encoding. Measurements decode it before integration.

## Calibration inputs and limits

- [Phase](phase.py) integrates a uniform cloud model and fits the ratio to the normalized RED, GRN and BL1 curves in [Mayorga et al., Table 2](https://arxiv.org/abs/1610.07679). The seventh-order residual is anchored at 0.855 at 40°. The input is held at 140° at larger angles. Rebuild checks [the coefficients](fit.txt) against the recomputed values. Keep the matching viewer coefficients synchronized if changing the model.
- [Grazing falloff](crescent.py) uses the [569 nm transects](crescent.csv) and [camera metadata](crescent.json) from Cassini ISSNA CL1/GRN observations N1358287783_1 and N1358288037_1, 15 January 2001. Each row gives the median calibrated I/F over 25 detector columns centered on zero-based column 927 or 117 respectively. Credit C. P. Porco, [NASA Planetary Data System](https://doi.org/10.17189/1520210), and the [Ring-Moon Systems Node](https://pds-rings.seti.org/cassini/iss/access_cruise.html) for the calibrated derivatives.
- The first strip determines the fit and the overlapping second strip tests repeatability. The computation assumes a radial slice along the phase plane, aligns the outer half-height, applies a Gaussian blur and normalizes to peak brightness. The exponent reached its bound of three. `crescent-fit.json` includes sensitivity to three blur widths. The inferred limb term is empirical. Neither this profile nor the broadband disk approximation measures absolute particle or pressure properties.
