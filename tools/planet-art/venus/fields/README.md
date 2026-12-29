# Venus · From ultraviolet observations to cloud fields

The northern strand runs above a branching fold at 223° E, 13° N. The illuminated edge of the fold gives way to a cool recess on approach. On the opposite hemisphere an inferred hook curls under a second, tapering branch near 337° E, 13° N. This is the hemisphere presented at J2000 after the runtime advances the weather.

## Reproduce the fields

Run at the checkout root with Python 3.12, C++17, FFmpeg and a fresh workspace outside Git. The reference build used Python 3.12.12, Apple Clang 17 and FFmpeg 9.0.1 on Apple silicon. Allow roughly 1 GB of disk space for the observations and outputs.

```sh
set -eu
work=$(mktemp -d)
tools=tools/planet-art/venus/fields
python3.12 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r "$tools/requirements.txt"
"$py" -B "$tools/test_fields.py"
"$py" -B "$tools/sources.py" "$work/observations" --download
"$py" -B "$tools/grid.py" "$work/observations" "$work/fork.bin"
"$py" -B "$tools/bake.py" "$work/fork.bin" "$work/fields"
"$py" -B "$tools/verify.py" "$work/fields" "$work/fork.bin" \
  --shipped public/static/textures/planets/venus
```

For offline use, point both source commands at a directory containing the four files in [sources.json](sources.json) and omit `--download`. Only the downloader uses the network. It verifies the SHA-256 and byte counts before accepting any product. The tools preserve downloaded originals and refuse existing bake directories. The grid command checks all sixteen channels against the v1 grid digest before writing.

To test another bake without storing duplicate masters, pass a **new** output directory to [bake.py](bake.py) and add `--compare "$work/fields"`. This compares both arrays exactly and writes the PNGs and bake log to the new directory. Compare its web directory to the original with `diff -r`. Compiler math and PNG compressors can vary. [reference.json](reference.json) records byte and decoded pixel hashes independently.

## What the observations constrain

The two [Akatsuki level 3b maps](sources.json) were acquired on orbit 35 on 23 December 2016. The 283 nm exposure was at 10:11:10.706 UTC and the 365 nm exposure at 10:14:45.184 UTC. They are the likely pair behind [Kevin M. Gill’s portrait](https://commons.wikimedia.org/wiki/File:Venus_-_December_23_2016.png), based on the disk geometry and internal patterns. The release specifies the day and filters but leaves exact acquisition times open. The fields use the original mission maps. Gill’s composite provided visual guidance.

- [grid.py](grid.py) fits a robust Minnaert approximation separately to each filter, tapers confidence near the limb and terminator and fills one suspect 283 nm spike. It shifts the earlier tracer 0.2° west and separates broad form, curls and fine residuals. The filter difference influences the cooler strands.
- [observed.py](observed.py) reconstructs v1 Deeper’s unlit palette. It preserves the broad and narrow components of the fold and evaluates their recess at coincident rays. The runtime separately shifts the lower deck and computes lighting through the upper field. The extra nonlinear shadow term specific to the study’s fork is approximated at zero offset.
- [circulation.cpp](circulation.cpp) authors the missing hemisphere. Adjust the paths named ribbon, curl, hook and turn to redirect the fronts. The eddies deform long streamers, while younger cells break up the most strongly stretched regions. Polar flows use separate planar coordinates and converge to one value at each pole.
- [bake.py](bake.py) gives the observed structure full weight above 0.815 confidence. Below 0.045 the weather is reconstructed. A smooth blend joins them. Local contrast and faint fine texture follow the active regions in the observed field. A soft shoulder above 1.54 brings the brightest residuals into storage range. No channels clip in the selected bake.

With area weighting, 22.10% of the globe has confidence above 0.66. The final blend gives 20.68% full observed weight, 7.67% mixed support and 71.65% reconstructed coverage. Cloud depth, color, visible contrast, small-scale additions and circulation away from the sampled epoch are artistic interpretations. UV contrast alone does not measure height.

## Output and checks

- `fields.npy` stores 2,048 rows × 4,096 columns × six float32 channels. Each sample spans 0.08789° or about 9.39 km along the equator at the 6,121.8 km reference radius. Longitude is `360 × (column + 0.5) / width` degrees east. Latitude is `90 − 180 × (row + 0.5) / height` degrees north. Repeat longitude and clamp latitude.
- `weights.npy` contains three planes of the same size. They hold resampled paired confidence, the observed structure weight and a local detail mask. Cubic interpolation can overshoot raw confidence by about 0.00001. The weight and mask remain bounded in [0, 1].
- The first three field channels are linear RGB deck coefficients. Decode `weather.png` as normalized RGB times 1.6. The final three channels represent upper cover, softened cover along the solar ray and variation in the deeper deck. Decode `optics.png` as (normalized RGB − 0.5) ÷ 0.8. Both files are RGB8 PNGs without color profiles. No terrain, illumination or camera view is baked in.
- The 512 × 256 startup pair uses 8 × 8 linear averages before quantization. Both tiers average each outermost row to one value. Total PNG transfer is 293,211 bytes for startup and 10,206,072 bytes for full detail. Two full RGBA8 textures with mipmaps require about 85.3 MiB.
- [verify.py](verify.py) compares Pillow and FFmpeg decoding, pole rows, wrapped differences, orientation and storage error. The ratio of seam RMS to ordinary inter-column RMS was 0.92 for full weather and 1.10 for full optics. At 58,399 high-confidence sample locations the recovered green channel correlated 0.99977 with its input. Reversing east, reversing north and shifting half a turn each yielded less than 0.31. See [motion checks](../validation/tracking.md) for projection and drift.

## Attribution

Adapted from Watanabe et al. (2025), [Venus Climate Orbiter Akatsuki Ultraviolet Imager Bundle v5.0](https://doi.org/10.17597/isas.darts/vco-00300), ISAS/JAXA DARTS, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes include photometric normalization, registration, filtering, artistic color, inferred depth, reconstructed coverage, relighting and simulated motion. The photographic reference is by JAXA/ISAS/DARTS/Kevin M. Gill, [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/).
