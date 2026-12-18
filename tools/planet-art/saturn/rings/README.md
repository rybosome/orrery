# Saturn’s rings · Honey and pearl

This is the ring reduction for Saturn v06. It connects three [Cassini UVIS](https://pds-rings.seti.org/cassini/uvis/) occultation products with calibrated [ISS](https://pds-rings.seti.org/cassini/iss/calibration.html) exposures, the [B2 color controls](material.json) and the [viewer](../../../../src/scene/saturn.glsl). It produces light-independent fields for Blender, angular transmission tables for the viewer and a small interactive offline comparison.

## Rebuild from the observations

Run from this directory using a fresh scratch folder, Python 3.12 and Node 22. The originals occupy about 100 MiB and stay outside Git. Only the fetcher needs a network connection for missing products.

```sh
work=$(mktemp -d)
python3.12 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r requirements.txt
"$py" -B test_pipeline.py
"$py" -B fetch.py "$work/ring-inputs"
"$py" -B bake.py "$work/rings" --observations "$work/ring-inputs"
"$py" -B verify.py "$work/rings" --report "$work/ring-verification.json"
node test-profile.cjs "$work/rings"
```

For offline use, add `--archive /path/to/cache` to the fetch command. It accepts a flat folder of the 25 files in [sources.json](sources.json), or the original Saturn project beside Jupiter’s foundation archive. Each file is verified against its SHA-256 before use. Run with assertions enabled and use a new output path on each bake.

Open `$work/rings/index.html` locally. Compare the C ring with inner and outer B as the line of sight dips toward the plane. Inspect Encke and Keeler near normal incidence. Use the comparison buttons to separate the single and multiple scattering estimates at the two wide-angle cameras. The graph uses a compact copy of the 1 km master with quantized depth and coefficients. The fits and validation read the full arrays.

The integration build on macOS ARM64, Python 3.12.12 and [these dependencies](requirements.txt) reproduced all [27 file hashes](approved.json), including the two ansa measurements. [Verification](verify.py) separately checks decoded data in 16 PNGs and two NumPy archives, including array names, dimensions, types and values. Different floating-point and compression libraries can affect file hashes. Inspect decoded differences before changing any reference.

## Start at the star

[Registration](registration.json) preserves both 10 km scans from the giant renderer work. [The coarse check](basis.py) tests all 6,227 samples per scan in the C through A interval. Both have 31 low-depth samples in Encke. β Centauri has quality flag 16 throughout that interval and only corroborates broad structure.

The finer product samples the same β Crucis ingress on 24 December 2008 at 1 km. [The reduction](material.py) carries the four flag-64 samples at 76,863–76,866 km from the unflagged coarse profile. It uses the detection ceiling as a lower bound for the 432 saturated valid readings. A 1.12 km Gaussian suppresses noise in thin regions, tapering out as normal optical depth approaches 0.2. Half-cell resampling centers the master at 66,500.5 through 141,499.5 km. Encke and Keeler have nominal edges, with the Encke ringlet retained. Radii are measured from the planet center in the equatorial plane.

The F-ring peak at 139,935 km is shifted to the [nominal](https://pds-rings.seti.org/saturn/saturn_rings_table.html) 140,224 km semimajor axis. The D ring and Roche Division use smooth estimates below the scan noise floor. See the [D68 phase measurements](https://arxiv.org/abs/1508.00261) and [F-ring model](https://arxiv.org/abs/1408.2536). The static, rotationally symmetric field omits spokes, clumps, eccentricity and faint material beyond F. Very near forward scattering, diffuse features can be much brighter than this approximation predicts.

## Fit visible brightness

[The camera record](registration.json) gives product IDs, flags, geometry and the index files behind them. The six 6 October 2004 frames cover two adjacent footprints at the right ansa of [PIA06193](https://science.nasa.gov/photojournal/the-greatest-saturn-portrait-yet/). Top-left coordinates in the release came from matching the central 664 × 664 pixels after a quarter turn and removing broad brightness gradients. [The sampler](ansa.py) skips both the text and binary VICAR headers, preserves signed calibrated radiance factors (I/F), takes a seven-row median and aligns the filter pairs across 110 overlapping columns. Affected lines in N1475767126_1 and N1475767164_1 lie outside the cut. Outer B and A anchor the local scale, leaving the Encke width as a check at 317–322 km.

[Material controls](material.json) keep the visible and ultraviolet measurements distinct. `driftKm` moves the ISS sample radii onto the UVIS profile. Green at 72.32° phase sets the brightness scale after subtracting 0.0018 I/F for scattered sky light. `prior` and `innerB` stabilize the ratio to a slab prediction near gaps. Seven rows of [PIA11142](https://science.nasa.gov/photojournal/a-full-sweep-of-saturns-rings/) supply bounded fine structure in A and B through `xAnchors` and `detailGain`. The processed mosaic has no role in depth retrieval. `tint` supplies B2 base colors and `chromaticWeight` adds local variations inferred from the red/green and blue/green ratios.

## Inspect the outputs

- `master/fields.npz` contains radius in km, normal depth, linear RGB scattering coefficients and region ID. `master/masks.npz` retains the source samples, quality flags, ceilings, intermediate reconstructions and color weights. `report.json` contains the registration and regional blocked fractions.
- [The bake](bake.py) evaluates transmission `exp(-u)` and the equal-angle limit `u exp(-u)` for each column before integrating any radial footprint. Here `u = τ/μ` and `μ` is the absolute sine of the elevation, tabulated at `(i/31)⁴`. At 1° elevation, inferring depth from spatially averaged normal transmission gives RMS error 0.10283 over 256 bins. Evaluating each column first reduces it to 0.00090.
- `web/rings.png` contains the padded pyramid. [The packer](pack.py) copies its levels into 68-row textures. Only `compact/256.png`, `compact/2048.png` and `compact/8192.png` ship. For each width W the first 34 rows contain the full level. A smaller width n starts at column W−2n in the bottom 34 rows. Read RGB as normalized linear data. In rows 0–31, transmission is `clamp(R + (B − 128/255)/254, 0, 1)` and the equal-angle term is `G/e`. Row 32 holds RGB scattering. Row 33 stores normal transmission, dust weight and mean depth divided by ten.
- [Precision checks](precision.py) test 810 quadrature cases per face. The full table’s half-transmission edges at 18° are 133,423 and 133,746 km on a 1 km test grid. [Transmission checks](through.py) cover 180 observer–Sun pairs including equal elevations. The largest RMS error across the annulus is 0.00439 near the plane.
- [Detector comparisons](photometry.py) use a separate integration through the slab, 13 samples per detector pixel and 47 points on the solar disk in partial shadow. [The camera fit](camera.py) uses ring features alone. In W1496954258_1, the projected shadow agrees with the 0.002 I/F detector cutoff within three rows at six columns. The cutoff and physical midpoint differ. Dense B remains too dark. At W1641131760_1 the green model overpredicts the blue-filter C ring and Division. [The narrow-angle fit](nac.py) uses B striations in N1469846141_2 and predicts 0.11039 against 0.11546 measured I/F. These images informed the model. Keep the [studio](../studio/README.md) and the live viewer as additional checks.

## Credits

J. E. Colwell, R. G. Jerousek, T. M. Becker and L. W. Esposito, _Cassini Orbiter Saturn UVIS Ring Stellar Occultations 3.0_, CO-SR-UVIS-HSP-2/4-OCC-V3.0, NASA PDS, 2020. Calibrated ISS products courtesy of the Cassini Imaging Team and NASA PDS Ring-Moon Systems Node. PIA06193 and PIA11142 by NASA/JPL/Space Science Institute. The radial reconstruction, color treatment and detector displays are adaptations. Retain the [NASA](https://www.nasa.gov/nasa-brand-center/images-and-media/) and [JPL](https://www.jpl.nasa.gov/jpl-image-use-policy/) use guidance and source credits.
