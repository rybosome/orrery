# Venus · Production tools

[Artwork and benchmark](../../../docs/planet-art/venus/README.md) · [Fields](fields/README.md) · [Cycles](studio/README.md) · [Ordinary Sol](validation/viewer.md) · [Feature tracking](validation/tracking.md)

Use a fresh directory outside the checkout for observations, master fields, scene and review. The field tools recover the exact Akatsuki grids from pinned products, reproduce the global cloud and optical maps, then verify both decoded pixels and the 32-bit fields. The packed Cycles scene can be rebuilt from the checked web files. Its independent node graph shares the approved empirical phase fit. The render order, Blender version and CPU settings matter to strict hashes.

## Full-body preview

Run `pnpm planet:preview --body VENUS` to inspect the production material at the UVI weather epoch. To reproduce the registered captures, use the project’s Playwright installation, Python 3.12 with the [field dependencies](fields/requirements.txt) and SpiceyPy 8.4.0, FFmpeg with libx264 and FFprobe. Run from the repository root. Choose a free loopback port. The commands use ANGLE Metal on macOS. Set `ANGLE=swiftshader` for a separate software run.

The [benchmark directory](validation/benchmark/) holds four unmodified registers from the [approved v1 manifest](../../../docs/planet-art/venus/approved/v1.sha256). They describe 13 stills, the full 540-frame camera flight, the minute at 60× and the two-speed comparison. The WebGL film script also uses these samples for the polar approach and uniform drift control. The [station generator](validation/viewer.md) adds 23 SPICE poses. No archived images or movies are needed for this replay.

```sh
set -eu
tools=tools/planet-art/venus/validation
out=$(mktemp -d)
benchmark="$tools/benchmark"
register="$out/stations.json"
manifest="$PWD/docs/planet-art/venus/approved/v1.sha256"
(cd "$benchmark" && grep -E '  (stills|passage|motion)/.*\.json$' "$manifest" | shasum -a 256 -c -)
python3.12 -B "$tools/stations.py" "$tools/cameras.json" "$register"
node "$tools/session.mjs" 58371 "$benchmark" "$register" "$out/preview" all full
node "$tools/session.mjs" 58371 "$benchmark" "$register" "$out/startup" all preview
node "$tools/session.mjs" 58371 "$benchmark" "$register" "$out/films" films full
python3.12 -B "$tools/track.py" "$out/films" "$benchmark" "$out/tracking"
node "$tools/session.mjs" 58371 "$benchmark" "$register" "$out/photometry" photometry full
node "$tools/session.mjs" 58371 "$benchmark" "$register" "$out/edge" edge full
node "$tools/uniform.mjs" "$out/controls"
VENUS_FLAT="$out/controls" node "$tools/session.mjs" 58371 "$benchmark" "$register" "$out/uniform" photometry full
```

The `pole` and `minute` tasks reproduce just the two revised clips. See [feature tracking](validation/tracking.md) for optional comparison with the original v1 movies.

## Comparison with archived visible observations

To compare the generated light profiles with the measured MESSENGER profiles, set `light` to the external research/light directory containing chords.csv, phase_targets.csv and regional/edges.csv. Keep the shell variables from the replay above. The flat controls isolate illumination from enhanced cloud contrast.

```sh
python3 -B "$tools/optics.py" "$out" "$light" "$out/optical-check.json"
```

## Measurement boundaries

The preview reads a linear half-float buffer before display compression. Integrated green divided by full phase is a proxy for the relative V curve. A single horizontal profile, normalized to its peak, is compared with the archived 31-row medians. The simulated profile uses 0.78 px Gaussian smoothing. The regional image uses a different scale and an independently aligned maximum gradient. Its 433 nm pixels are about 4.16 km across. The uncalibrated scale of the 559 nm edge rules out a precise distance comparison.

The shader evaluates a bounded slant factor inside the disk and a two-sided tangent above it. The numerical column test integrates density along a physical ray. The simple on-disk mixture underestimates the path at exact tangency, where pure exponential transmission can differ by 0.16. A tighter fit altered the edge width by 0.04 px and gave no improvement to the measured disk profiles. The exterior tangent column differs from direct integration by less than 0.03%. Phase gains through 160° come from the approved controlled uniform-deck integration. A separate high-phase source is fitted to the long-range crescent. Avoid treating the fit as an independent prediction of droplet size or a spectrum.
