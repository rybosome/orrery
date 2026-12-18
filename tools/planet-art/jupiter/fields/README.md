# Jupiter field source · June 2019

These tools rebuild the approved v05 cloud state from seven [Hubble OPAL](https://doi.org/10.17909/T9G593) mosaics. They generate the 16-bit globe and registered surveys, six masks, the web textures and the two-tile atlas. The renderer supplies light and atmospheric path lengths.

## Reproduce v05

Run these commands from this directory with Python 3.12, a little-endian machine and a C++17 `clang++` on PATH. Use a scratch directory outside Git. Allow about 3 GB of free disk including intermediates and 182 MB of FITS inputs. The build reads the input checksums before decoding the images. Only the fetch command needs network access for missing files.

```sh
work=$(mktemp -d)
python3.12 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r requirements.txt
"$py" -B test_pipeline.py
"$py" -B fetch.py "$work/observations"
"$py" -B benchmark.py "$work/benchmark" --observations "$work/observations"
"$py" -B bake.py "$work/fields" --observations "$work/observations" --workers 6
"$py" -B verify.py "$work/fields" --report "$work/verification.json"
```

To use a local archive, skip `fetch.py` and pass the directory of `2019a-*.fits` files named in [opal.json](opal.json). The fetcher verifies existing files and fails if the bytes differ. Use an empty output directory per run. The output includes a copy of the three weather controls in `src/`.

The independent integration bake used four workers with Apple clang 17, ARM64, Python 3.12.12 and the [pinned packages](requirements.txt). It matched all 38 [approved hashes](approved.sha256), including the intermediate grids. A different compiler, floating-point implementation, image library or compression library can change these digests. Inspect decoded pixels and registration before accepting a new reference. Keep the original hashes as controls.

## Reproduce the approved B3 images

[The benchmark tool](benchmark.py) independently projects the five visible OPAL planes onto a 71,492 × 66,854 km oblate figure. It uses the original navigated maps before the later repairs and reconstruction. The camera is on the equator at 4.6 equatorial radii, with north up and the Sun at 40° phase to the right. The red–blue centroid places the Spot at 286.73° W and the camera 14° farther west. Each band receives its own Minnaert response. The script combines full-strength core pigment and wake contrast, integrates supersamples in linear light and applies the study exposure of 0.855. These lit images serve only as visual controls.

[Camera settings and checksums](benchmark.json) record B3's disk, wake and thumbnail. Each station lists pixel width and height, samples per axis, horizontal and vertical offsets and field width in projected equatorial radii. The monochrome thumbnail uses linear luminance before the display transfer. The command above checks all four PNGs against their original hashes.

## Read the observations

[OPAL cycle 26](https://archive.stsci.edu/hlsp/opal/opal-jupiter-cycle-26) rotation A covers 26 June 2019, 08:14–16:37 UTC. [The manifest](opal.json) records HST WFC3/UVIS product URLs, hashes, exposure identifiers and times, OPAL I/F multipliers, limb coefficients and the linear color matrix. Credit NASA, ESA, A. A. Simon, M. H. Wong and the OPAL team. STScI is operated by AURA under NASA contract NAS 5-26555. Retain the [dataset attribution](https://doi.org/10.17909/T9G593), [project acknowledgement](https://archive.stsci.edu/hlsp/opal) and modification record. See [MAST data use](https://archive.stsci.edu/publishing/data-use).

- OPAL has navigated each band to System III and removed the large limb trend. The first F467M and F631N exposures start 633 s apart. Do not stack raw camera coordinates, rotate the mosaics again or apply another limb correction to the data. Input samples run north to south, with east longitude increasing from 0°. The 3600 × 1800 grids have ten samples per degree of **planetographic** latitude and longitude.
- [Source recovery](recover.py) converts five bands to visible linear RGB with the frozen B3 matrix. Its rows follow F395N, F467M, F502N, F631N, F658N. The study interpolated reflectance between pivot wavelengths and integrated at 1 nm intervals from 380 to 780 nm under D65 with the CIE 1931 2° observer, normalized per sRGB channel. F547M supports repairs and local motion checks. Methane absorption in FQ889N informs relative upper coverage and haze. The fields cannot determine absolute altitude or pressure.
- Regressions use unaffected bands near the satellite crossing, shadow and mosaic cuts. The main blue join lies at column 611.5. The correction checks short-range offsets against F502N and F547M before adjusting the shoulder. A local green/magenta trim preserves luminance and the red–blue difference. `build/source/` records the repair masks and coefficients in original OPAL order. The treatment retains the B3 tonal gain, 1.32 chroma factor and separate terracotta core and wake contributions. This is enhanced and reconstructed visible color.
- Beyond about 68° absolute latitude, coverage and resolution taper. The shape of the polar circulation follows the observed pattern of eight northern and five southern companions around the main cyclones ([Adriani et al.](https://doi.org/10.1038/nature25491)). Their positions, colors and smaller eddies are reconstructed. No Juno or Cassini image pixels enter the data.

## Edit and inspect the flow

[Weather](weather.json) defines the seed, gains, jet envelopes, control paths, storm centers and independent polar systems. [The sampler](field.cpp) follows both the structure tensor of the observed color and the directed flow controls. The preferred curves in [filaments.json](filaments.json) inject narrow, tapered variations of dye. [Circulation controls](circulation.json) govern asymmetric internal cells and plume sources. The [tracer integrator](circulation.hpp) samples two related stream functions with 32 midpoint steps. The bake removes a broad average at 0.41° to preserve the mean pigment. This produces one fixed weather state. The synthetic rates do not measure wind speeds.

To compare edits, retain the same seed and use a new output folder. For example, the following commands bake two quick views and run the full diagnostics on the previous complete bake.

```sh
"$py" -B bake.py "$work/sketch" --observations "$work/observations" --sets sketch-core sketch-wake
"$py" -B audit.py "$work/fields" "$work/fields/review"
"$py" -B scales.py "$work/fields" "$work/observations"
"$py" -B compress.py "$work/fields" "$work/fields/review/optics"
```

The audit compares a four-by-four integration of each nested survey against its parent, checking the joins, longitude wrap and both poles. The scale diagnostic measures local contrast against the unlit B3 reconstruction. The codec experiment compares optical map encodings over 235,620 samples with a simplified transfer. It does not include display mapping, phase calibration or the high-phase grazing term.

| Output             | Dimensions  | Coverage                   |
| ------------------ | ----------- | -------------------------- |
| `master/`          | 8192 × 4096 | Whole globe, 0° E centered |
| `regions/wake/`    | 4096 × 2048 | 40–88° E, 30–6° S          |
| `regions/hook/`    | 4096 × 2048 | 48–60° E, 20–14° S         |
| `regions/wake.jpg` | 2048 × 2048 | Wake on top, hook below    |

All output maps have north up and east to the right. Decode color as sRGB, then multiply linear RGB by 1.20. Optics is raw linear data with upper fraction in red, haze in green and a convection index centered at 0.5 in blue. Each survey uses the same angular functions at higher sampling density. [Atlas packing](atlas.py) averages in linear light. The approved viewer uses `preview/{color,optics}.jpg` at startup, `2k/{color,optics}.jpg` at medium detail, then `4k/color.jpg`, the shared `2k/optics.jpg` and `regions/wake.jpg` at full detail. The higher resolutions and lossless optics references support comparisons.
