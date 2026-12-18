# Saturn · Reconstruct the August 2025 atmosphere

[Full workflow](../README.md) · [Approved B2 study](../benchmark/README.md) · [Observation manifest](opal.json) · [Cloud controls](controls.json) · [Approved hashes](approved.sha256)

Saturn v06 uses the v03 cloud fields. The weather and seasonal colors represent 29 August 2025. The viewer rotates them in IAU_SATURN and computes the lighting and ring shadows for the selected date.

## Build outside the checkout

The reference bake used Python 3.12.12, Apple Clang 17 with C++17, FFmpeg 9.0.1 and a little-endian arm64 host. Start at the checkout root. Use an empty output folder and allow about 1 GB for the observations and primary outputs.

```sh
work=$(mktemp -d)
tool=tools/planet-art/saturn
python3.12 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r "$tool/fields/requirements.txt"
"$py" -B "$tool/fields/test_pipeline.py"
"$py" -B "$tool/fields/fetch.py" "$work/opal"
"$py" -B "$tool/fields/bake.py" "$work/fields" --observations "$work/opal"
"$py" -B "$tool/fields/verify.py" "$work/fields" --report "$work/checksums.json"
```

Only [fetch.py](fetch.py) accesses the network. Supply `--archive "$archive"` for an offline copy from a flat directory or the original Saturn archive. The latter keeps the OPAL files in `studies/opal` and `production/fields/inputs`. Existing inputs must match the expected SHA-256. A bad or partial download fails verification before installation.

[verify.py](verify.py) compares 23 files including the uncompressed little-endian 16-bit RGB streams. It also decodes both masters independently with FFmpeg and checks the decoded values against the raw streams. Different math or codec libraries may affect the results. Inspect the per-file report, `outputs.json` and the numerical tests in `checks.json` before judging a mismatch.

Two optional commands reproduce the polar projection, B2 camera studies, magnified local contrasts and codec trials.

```sh
"$py" -B "$tool/fields/views.py" "$work/fields"
"$py" -B "$tool/fields/packing.py" "$work/fields"
```

The Lambert views in `review/` isolate pigment at fixed camera angles. Use the ordinary Sol viewer for appearance. For new weather, edit [controls.json](controls.json) and bake to a separate directory. The seed controls inferred local circulation, travel adjusts shear, and the contrast controls govern jets, vortices and the polar front. The hexagon phase is in harmonic degrees. Stratification 2 uses four samples per master texel. The approval vector records the B2 color choices in [weather.cpp](weather.cpp). New variants will differ from the reference hashes.

## Source and recovery

[Hubble OPAL](https://doi.org/10.17909/T9G593) provides eleven limb-corrected WFC3/UVIS FITS maps. The [manifest](opal.json) records archive URLs, dates as exposure start and end in MJD, dimensions, Minnaert exponents, I/F factors, both release notes and hashes. [observations.py](observations.py) checks the headers and calibration tables before scaling to I/F. The 1800 × 900 source grid spans 0.2° per sample, about 210 km at the equator. Independent resolution varies with viewing geometry.

- **Visible color.** Use F395N, F467M, F502N and F631N from rotation A, 05:53–14:20 UT. [The spectral weights](palette.json) interpolate in wavelength, hold the endpoints and integrate from 380 to 780 nm at 1 nm under D65 with the CIE 1931 2° observer. A flat reflector gives unit linear RGB. [The offline tests](test_pipeline.py) repeat the integration. The sparse passbands and residual mosaic differences limit color fidelity. B2's added amber, high-latitude cooling and belt contrast are artistic choices.
- **Coverage.** [recover.py](recover.py) keeps source rows 85–415 and 478–842 inclusive. Between 6.9° N and 5.7° S, rings and shadows interrupt the weather. Interpolate the zonal medians, taper the azimuthal detail and restore low-contrast tracers. Extend the last reliable palette values beyond 72.9° N and 78.5° S. The caps, eye walls and fine flows are reconstructed. The separate methane-band FQ889N signal has longitudinal mosaic errors, so only a smoothed zonal profile guides coverage and haze.
- **Repeatability.** [phase.py](phase.py) estimates row shifts in F502N, F631N and F763M across both 2025 rotations. The second rotation checks confidence, local activity and common landmarks. The smoothed offsets in `wind.csv` guide tracer shear. Different exposure times and mosaic joins limit wind interpretation. [cells.py](cells.py) selects 142 guides from 178 local peaks and adds 47 synthetic polar guides. Sizes, circulation direction, narrow braided filaments and cloud heads are inferred.
- **Polar waves.** Near 63° S the strongest low harmonic in F631N and F763M is order ten in both 2025 rotations. Keep nearby modes so the individual crests vary. See the [southern wave investigation](https://pmc.ncbi.nlm.nih.gov/articles/PMC13537229/). The northern signal is less reliable in 2025. The 19–20 June 2019 F502N and F631N maps support an order-six front at 78° N. Its red-channel phase of 148.9° guides the reconstructed hexagon. Its 2025 orientation remains uncertain. Only the prior for morphology and direction comes from 2019.

The original grid starts at 360° west and decreases west longitude toward the right. The `masks/` diagnostics retain that indexing. In `quality.npz`, valid marks positive samples in all four visible bands, usable includes row screening and clipped marks residual bounds. Support measures agreement between rotations. Confidence folds in the latitude taper and usable coverage. See `recovery.json` for phase measurements, `triggers.csv` for the peaks and `cells.json` for the selected guides.

## Output contract

Both files under `master/` are 8192 × 4096 RGB16 PNGs. North is up and east increases to the right. For sample centers, east longitude is (x + ½) × 360 / width − 180 and planetographic latitude is 90 − (y + ½) × 180 / height. Longitude wraps and latitude clamps. The latitude follows the normal of the 60,268 × 54,364 km ellipsoid. The finer master grid samples unresolved tracers along with observed structure.

- **Color** decodes as sRGB. Multiply linear RGB by 1.20 for the B2 pigment before atmospheric lighting.
- **Optics** stores relative upper coverage, haze variation and fine convection in linear R, G and B. Map means are 0.4993, 0.4999 and 0.4993. The available filters cannot uniquely determine the vertical aerosol profile.

The rebuilt pigment correlates 0.646 with cleaned OPAL structure. Absolute correlations are below 0.025 after reversing longitude, shifting 180° or swapping poles. The zonal profile differs from B2 by 0.180 sRGB codes RMS between 69° S and 68° N. The color seam RMS is 1.05 times that between ordinary neighboring columns and the two outermost rows are constant.

The web pairs under `web/` use linear-light area reduction and 4:4:4 JPEG. Values below cover only the atmosphere. The error proxy uses 250,000 deterministic master sample centers and a simple unshadowed cloud response before viewer filtering.

| Tier    | Color and optics widths | JPEG qualities | Combined bytes | RGBA8 with mips | Near-normal RMS in sRGB codes |
| ------- | ----------------------- | -------------- | -------------: | --------------: | ----------------------------: |
| Preview | 512, 256                | 96, 89         |         36,775 |        0.83 MiB |                          1.68 |
| Medium  | 2048, 1024              | 97, 90         |        557,278 |       13.33 MiB |                          0.98 |
| Full    | 4096, 2048              | 98, 93         |      2,328,419 |       53.33 MiB |                          0.75 |

The isolated color test improved RMS from 0.748 to 0.737 codes with an 8K quality-97 JPEG for 128 MiB of extra texture residency. The full pair uses the 4K color and 2K optics maps.

## Credit

Hubble OPAL by NASA, ESA, A. A. Simon, M. H. Wong, the OPAL team and STScI/MAST, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes include visible color estimation, screening, reprojection, contrast adjustment, reconstruction and procedural fine structure. [Image credits](../../../../CREDITS.md).

> This work used data acquired from the NASA/ESA HST Space Telescope, associated with OPAL program (PI: Simon, GO13937), and archived by the Space Telescope Science Institute, which is operated by the Association of Universities for Research in Astronomy, Inc., under NASA contract NAS 5-26555. All maps are available at http://dx.doi.org/10.17909/T9G593.
