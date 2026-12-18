# Honey and pearl · Rebuild the B2 benchmark

[Fourteen approved views](../../../../docs/planet-art/saturn/benchmark/B2.json) · [All 31 stations](../../../../docs/planet-art/saturn/benchmark/stations.json) · [Production weather](../fields/README.md) · [Production rings](../rings/README.md)

B2 defines the belt palette, large weather pattern, ring balance and cameras that guided Saturn v06. The [CPU study](light.cpp) retains the original exposure of 1.185, 0.0005 rad solar radius and controls of 118 / 110 / 54 / 0 / 88. The amber adjustment is strongest around 18° N. Southern latitudes receive 88% of that treatment. The original pole defines color only. Production reconstructs the polar circulation, refines the weather and solves a different light model.

## Repeat the comparison

Use the [field environment and OPAL archive](../fields/README.md) and [Cassini archive](../rings/README.md). From the checkout root, run the following after preparing the Python environment. Existing verified inputs can be reused. Both fetchers accept `--archive "$archive"` for local material.

```sh
tool=tools/planet-art/saturn
"$py" -B "$tool/fields/fetch.py" "$work/opal"
"$py" -B "$tool/rings/fetch.py" "$work/ring-inputs"
"$py" -B "$tool/benchmark/rebuild.py" "$work/benchmark" \
  --observations "$work/opal" --inputs "$work/ring-inputs" --all
```

Choose an empty output folder. The default traces the 14 originals in `frames/`. The optional `--all` adds 17 diagnostics in `proof/`, covering low Sun, edge-on, the Encke gap, high phase and the crossing. [rebuild.py](rebuild.py) checks the tracked PNGs and compares each regenerated PNG and decoded RGB stream against the archived hashes. See `verification.json` for both comparisons. The reference environment used Python 3.12.12, Apple Clang 17 and FFmpeg 9.0.1 on arm64. Encoder differences can change the file digest while leaving decoded RGB unchanged.

## How the study differs from the production bake

The [input checks](samples.sha256) cover the four active arrays from the original study. The preparation script reconstructs those samples directly from observations. It takes the cameras and color settings from the frozen JSON. Its tracer omits the unused 2019 alternate and interactive color mixer. The source and reference paths inside B2.json document the historical study archive. The repository version uses the shared archive manifests below.

1. Recover [OPAL rotation A](../fields/opal.json) from 29 August 2025 with the four-filter [visible estimate](../fields/palette.json). Bridge the obscured equator, extend the zonal medians at high latitudes and smooth the residual. B2 predates the production repeatability test, storm guides and tracers.
2. For C through A, use [Cassini UVIS β Cru](../rings/sources.json) at 10 km. Clamp negative optical depths to zero and saturated values to the recorded ceiling. The prototype uses the nearest scan center after rounding to a kilometer. Production uses a finer profile and angular filtering.
3. Use seven rows from the green channel of [PIA11142](https://science.nasa.gov/photojournal/a-full-sweep-of-saturns-rings/) for bounded, relative brightness variation within A and B. Taper near edges. The occultation sets the gap locations. The study uses a provisional slab response, directional indirect light and only the main rings.

Hubble OPAL credits and modifications are in the [field notes](../fields/README.md#credit). The Cassini ISS mosaic is credited to NASA/JPL/Space Science Institute. Cassini UVIS stellar occultations by J. E. Colwell, R. G. Jerousek, T. M. Becker and L. W. Esposito, CO-SR-UVIS-HSP-2/4-OCC-V3.0, NASA Planetary Data System. [Image credits](../../../../CREDITS.md).
