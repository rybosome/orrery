# Saturn v06 · Honey and pearl

[Approval and pictures](../../../docs/planet-art/saturn/README.md) · [B2 ray tracer](benchmark/README.md) · [Clouds](fields/README.md) · [Rings](rings/README.md) · [Blender](studio/README.md) · [Release hashes](manifest.json)

The viewer uses [nine registered files](../../../public/static/textures/planets/saturn-2025), the [Sol appearance](../../../src/scenes/saturn.ts) and the [coupled shader](../../../src/scene/saturn.glsl). A normal build needs no observations, authoring tools or special environment. The commands below rebuild those files and the editable reference scene. Use a fresh scratch directory outside the repository. Keep the full observations, masters, Blender files, render sequences and generated galleries there.

## From observations to a packed scene

The reference system used an Apple M4 Pro, Python 3.12.12, Apple Clang 17 with C++17, FFmpeg 9.0.1, Node 22 and Blender 5.3.1. Set `BLENDER` to the Blender executable if needed. Start from the repository root. Both fetchers accept `--archive /path/to/archive` for offline use. They check original file hashes before baking.

```sh
work=$(mktemp -d)
tool=tools/planet-art/saturn
python3.12 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r "$tool/fields/requirements.txt" -r "$tool/rings/requirements.txt"
for part in fields rings studio
do
  "$py" -B "$tool/$part/test_pipeline.py"
done
"$py" -B "$tool/fields/fetch.py" "$work/opal"
"$py" -B "$tool/rings/fetch.py" "$work/ring-inputs"
"$py" -B "$tool/benchmark/rebuild.py" "$work/benchmark" --observations "$work/opal" --inputs "$work/ring-inputs" --all
"$py" -B "$tool/fields/bake.py" "$work/fields" --observations "$work/opal"
"$py" -B "$tool/fields/verify.py" "$work/fields"
"$py" -B "$tool/rings/bake.py" "$work/rings" --observations "$work/ring-inputs"
"$py" -B "$tool/rings/verify.py" "$work/rings"
node "$tool/rings/test-profile.cjs" "$work/rings"
"$py" -B "$tool/release.py" --fields "$work/fields" --rings "$work/rings" --export "$work/release"
"$py" -B "$tool/studio/rebuild.py" --fields "$work/fields" --rings "$work/rings" --out "$work/studio" --all
```

[release.py](release.py) checks file digests and decoded RGB against the three shipped triplets. The studio uses the 16-bit masters and the 1 km profile. Open `$work/studio/Saturn.blend` for the [editable controls](studio/START.md) and `$work/rings/index.html` to inspect the profile. The [studio checks](studio/README.md) include solar disk sampling and independent integration of light exchange.

## Compare the ordinary viewer, full-body preview and Cycles

Install the repository dependencies and Playwright Chromium. Build once, then start each server in a separate terminal. The production server uses `dist`. Leave the normal sky and postprocessing enabled.

```sh
pnpm install --frozen-lockfile
pnpm exec playwright install chromium
pnpm build
pnpm preview --host 127.0.0.1 --strictPort --port 4410
```

```sh
pnpm planet:preview --body SATURN --no-open --port 4413
```

In the shell with the original `work`, `tool` and `py` variables, run the following. To check one view, append its name after the capture mode. See [the 31 Sol cameras](stations.json) and [seven additional studio cameras](studio/additional.json). For the whole set use a desktop with an 8192-pixel texture limit or higher. The default browser backend is Metal on macOS and SwiftShader elsewhere. Set `ANGLE` to override it.

```sh
for mode in preview calibrated sol
do
  node "$tool/capture.cjs" "$work/viewer" "$mode"
done
node "$tool/capture.cjs" "$work/viewer" isolate north threads unlit encke registered
"$py" -B "$tool/studio/checks/verify.py" "$work/studio" --web "$work/viewer/calibrated"
"$py" -B "$tool/review.py" "$work/viewer" "$work/studio" "$work/comparison"
```

Open `$work/comparison/index.html` offline. The slider compares registered frames. Sol includes the sky and uses adaptive detail. The [preview](../../../docs/planet-preview.md#inspect-mutual-shadows) pins a tier and omits sky. Compare Cycles and calibrated WebGL in linear space with the verification report. Three oversized off-axis cameras (`distant`, `nac`, `brow`) restore in Sol at an ordinary viewport. Their exact crops use the preview. The other 28 crops include the Encke gap and the C ring crossing at J2000 (`threads`). Check `comparison.json` for the error inside the projected oblate limb and the two measured gap edges.

For the fixed-Sun passage, held-observer seasonal sweep and edge-on crossing, use [motion.cjs](motion.cjs). The first 151 passage positions follow one cloud point. Each sequence records the camera and light vector alongside the frames.

```sh
"$py" -B "$tool/passage.py" "$work/viewer"
for clip in passage season edge
do
  node "$tool/motion.cjs" "$work/viewer" "$clip"
  ffmpeg -v error -n -framerate 30 -i "$work/viewer/$clip/%03d.png" \
    -vf "scale=out_color_matrix=bt709,format=yuv420p" -colorspace bt709 \
    -color_trc iec61966-2-1 -color_primaries bt709 -c:v libx264 -crf 11 \
    -threads 4 -g 30 -preset medium -movflags +faststart "$work/$clip.mp4"
done
```

## Streaming and cost

| Level   | Color and optics widths | Ring bins | File bytes | Approximate GPU memory |
| ------- | ----------------------- | --------: | ---------: | ---------------------: |
| Preview | 512 and 256             |       256 |     63,077 |               0.90 MiB |
| Medium  | 2048 and 1024           |      2048 |    722,662 |              13.86 MiB |
| Full    | 4096 and 2048           |      8192 |  2,911,095 |              55.46 MiB |

Add the resident preview to the selected tier. These estimates exclude CPU buffers, temporary swaps and the shared sky copy. Full detail starts at 512 projected globe pixels while focused. Devices reporting 2 GB or less, or a texture size limit below 8192, use at most medium in Sol. The normal 1440 × 960 focus used medium in headless Chromium 145 on Metal. On localhost it reached preview at 427 ms and detail at 508 ms. Median frame submission interval was 8.3 ms. SwiftShader took 271 ms per frame at 1040 × 800. These are local measurements. Physical phones remain untested.

For a new version keep the approved references fixed, rebake into a separate directory, compare ordinary Sol and Cycles at the same poses and follow [the attribution workflow](../../../assets/README.md) before replacing any registered file.
