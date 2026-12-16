# TRAPPIST-1 b · The Drowned Ring

This offline authoring pipeline builds a hypothetical rocky surface. It samples a deterministic three-dimensional terrain model, bakes texture maps, assembles a packed Blender scene and captures the real Orrery preview. The [A3 references](../../../docs/planet-art/trappist-1b/approved/) are for visual comparisons only. No image supplies the elevation, rock colors or lighting.

## Setup

Run the commands below from the checkout root. Use a separate Python environment outside the repository. The tested setup was Apple Silicon, Apple Clang 17, Python 3.12.12, 24 GB unified memory and at least 8 GB of free space for a build.

```sh
tool=tools/planet-art/trappist-1b
venv="$HOME/.venvs/orrery-planet-art"
python3.12 -m venv "$venv"
export PYTHON="$venv/bin/python"
"$PYTHON" -m pip install -r "$tool/requirements.txt"
"$PYTHON" -B "$tool/test_pipeline.py"
```

The map build needs a little-endian machine and a C++17 compiler with threads and filesystem support. The full build also needs Blender 5.3.1 with Cycles, FFmpeg, Node 22, the checkout's installed pnpm dependencies and Playwright Chromium. Prepare the browser once with `pnpm exec playwright install chromium --only-shell`. No packages are installed by the build script. After setup all rendering and capture run locally.

## Rebuild

Choose a new absolute output path outside the checkout for each build. A maps-only run includes both regional surveys, both runtime sizes and the numerical checks. The full command also runs those steps, so choose just one for a given output.

```sh
MAPS_ONLY=1 bash "$tool/rebuild.sh" "$HOME/OrreryArt/b-maps"
bash "$tool/rebuild.sh" "$HOME/OrreryArt/b-full"
```

Override `PYTHON`, `CXX` or `BLENDER` with executable paths. Defaults are `python3`, `clang++` and `blender`. `THREADS` sets terrain sampling concurrency, default 12. The reference CPU renders use ten threads. The launcher rejects existing outputs, including symlink destinations. Interrupted builds leave their files for diagnosis. Use another directory to retry.

### Edit geography

Open `blender/TRAPPIST-1b.blend` in a completed build. Frame 1 is the matched camera. Press F12 for the displaced surface. The timeline selects cameras and lighting tests. The 92 editable centerlines are in the hidden Geography controls collection. Follow the [curve editing guide](controls.md), then export an edited copy to a fresh file.

```sh
blender -b "$HOME/OrreryArt/edited.blend" --python-exit-code 1 \
  -P "$tool/controls.py" -- --export "$HOME/OrreryArt/edits/geography.hpp"
bash "$tool/rebuild.sh" "$HOME/OrreryArt/b-edited" "$HOME/OrreryArt/edits/geography.hpp"
```

The optional header accepts only numeric knot edits in the existing stroke layout. The build copies it into the external output so Blender and the terrain sampler use identical coordinates. Curve edits require a new bake.

## Outputs and checks

| Path in the build           | Contents                                                                                                                       |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `maps/`                     | 16384 × 8192 equirectangular globe, north up, seam at 180°                                                                     |
| `tile/` and `crest/`        | 4096² gnomonic surveys, 1,400 km at 97°W 13°N and 2,750 km at 59°W 14°N                                                        |
| `web/4k/` and `web/8k/`     | Color and tangent normals in 4:4:4 JPEG, linear grayscale roughness in PNG, settings and error measurements in `material.json` |
| `checks.json`               | Elevation range, height precision, east and north normal checks, seam statistics and output metadata                           |
| `blender/`                  | Packed scene, matched render, regional views, alternate lighting, clay and unlit color                                         |
| `orrery/` and `orrery-4k/`  | Three.js captures with 8K and 4K runtime maps                                                                                  |
| `review/` and `review.html` | Atlas, comparison sheets, reopened frame and decoded-pixel check, plus an offline gallery. Keep the images beside the page.    |

The global reference radius is 7,119 km. The matched camera faces 90°W. Stroke longitude is the eastward offset from that meridian. Each survey retains `surface.bin` sampling data, float32 `elevation-km.tif`, eight geological masks, `height.png`, albedo, roughness and tangent normals. Decode the 16-bit height with `km = 40 × value / 65535 − 20`. Physical gradients are scaled by four in the normal map. Blender displays relief at 4.3×. The WebGL preview uses a smooth sphere, neutral fill and no regional insets.

The generator uses native floating-point optimization. Different CPUs, compilers, codecs or renderers can produce different samples. The full build reopens the packed scene in a new Blender process and compares the first render pixel by pixel at 16 bits per channel. The offline gallery allows independent visual review of the results. The regional A3 study and rendered breach have independent scales.

### Check an existing export

```sh
out="$HOME/OrreryArt/b-maps"
"$PYTHON" "$tool/verify.py" "$out"
node "$tool/preview.mjs" --maps "$out/web/8k" --out "$out/preview-test" \
  --blender --normal-scale 1.7 --roughness 1 --phase 53 --views matched,far,north,south
```

The capture helper starts the local preview in the current checkout and closes it after writing fresh PNG files. The matched capture crops the canvas to a 91% disk while preserving the camera distance. Use `node "$tool/preview.mjs" --help` for additional views.

### Iterate without rebuilding the entire portfolio

To test a terrain edit, use the last build’s compiled `terrain` executable or recompile from the edited C++ source using the flags in [rebuild.sh](rebuild.sh). These commands make a small global proof. The global pass omits the regional insets. Check the full surveys before judging a close approach.

```sh
trial="$HOME/OrreryArt/b-study-01"
mkdir "$trial" || exit 1
"$out/terrain" 4096 "$trial/maps" 8
"$PYTHON" "$tool/bake.py" "$trial/maps"
blender -b --factory-startup --python-exit-code 1 -P "$tool/blender.py" -- \
  --maps "$trial/maps" --out "$trial/blender" --size 960 --samples 8 \
  --phase 53 --relief 4.3 --gain 1.15 --ls 0.5 \
  --views matched,full,quarter,grazing,far,north,south,detail,clay,albedo,distant
node "$tool/preview.mjs" --maps "$trial/maps" --out "$trial/orrery" \
  --blender --phase 53 --normal-scale 1.7 --roughness 1 \
  --views matched,full,quarter,grazing,far,north,south,detail,distant
"$PYTHON" "$tool/contact.py" "$trial"
```

The capture helper accepts `--radius-km` for another body's close-up scale. Use `--custom name,longitude,latitude,distance,phase` for new stations. Distance is measured from the center in body radii. See the [visual review sequence](../../../docs/planet-art/README.md) and the [b case study](../../../docs/planet-art/trappist-1b/README.md) for how to judge the results.
