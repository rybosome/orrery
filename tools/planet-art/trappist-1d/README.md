# TRAPPIST-1 d · The Cleft

Follow the [four approved studies](../../../docs/planet-art/trappist-1d/README.md) from the broad northern opening to the narrow bend at the wedge. [Spherical paths](geography.hpp), [terrain](terrain.cpp), [impacts](impacts.hpp) and [slope relaxation](relax.hpp) generate the surface. The four illustrations enter the review gallery only. The [scene](../../../src/scenes/trappist1.ts) uses the three 4K exports.

## Start in the checkout

Run from the repository root. Choose a **new absolute directory outside the checkout** for each build. The production build filled about 6.5 GiB. Allow extra room for scratch files, the app build and a second bake if checking reproducibility. Use a path without `=` or `|` for the Swift layouts.

```sh
tool=tools/planet-art/trappist-1d
out="$HOME/OrreryArt/d-cleft"
venv="$HOME/.venvs/orrery-d"
python3.12 -m venv "$venv"
export PYTHON="$venv/bin/python"
"$PYTHON" -m pip install -r "$tool/requirements.txt"
"$PYTHON" -B "$tool/test_pipeline.py"
MAPS_ONLY=1 bash "$tool/rebuild.sh" "$out"
```

The offline tests exercise the editable knots, survey framing, output isolation and resume checks. They run in temporary folders with the Python standard library alone. For a quick staging check without the large bake, replace `MAPS_ONLY=1` with `STAGES=prepare`.

The map build needs Clang with C++17, a little-endian host and the [pinned packages](requirements.txt). It creates the global master, four surveys and three runtime sizes, then checks their channels, slopes, registration and blended edges. See `maps.log` and `review/` in the output directory.

## Render and review

The reference build used Apple silicon, Apple Clang 17, CPython 3.12.12, Blender 5.3.1 on CPU and Node 22.17.0. For the remaining steps install Blender, FFmpeg, the macOS Swift and AppKit toolchain for layout sheets, the locked pnpm packages and Playwright Chromium. Set `BLENDER` to the executable if needed. The script checks the standard macOS app location, then PATH.

```sh
pnpm install --frozen-lockfile
pnpm exec playwright install chromium --only-shell
RESUME=1 bash "$tool/rebuild.sh" "$out"
```

Open `review.html` in the output folder. Keep that directory together for offline inspection. A single `bash "$tool/rebuild.sh" "$out"` with a fresh destination runs the entire sequence. No previous planet build is required.

- [Settings](settings.env) fix the production resolutions, cameras and illumination. `THREADS` controls the terrain workers (11 by default), `BLENDER_THREADS` the renderer (10). Set `PYTHON`, `BLENDER` and `NODE` for executable locations.
- The wrapper copies the source and four studies to the build. Resume checks the copies, including the chosen geography. Use a new build after a source change. For an interrupted step, check its log and preserve any partial products separately before retrying. The large stages expect fresh output folders.
- To run a subset after the bake, use e.g. `RESUME=1 STAGES="render reopen" bash "$tool/rebuild.sh" "$out"`. Stages run in the listed order. Supply their prerequisites. A full resume skips completed stages except `audit`, `reopen`, `measure`, `plates`, `review` and `catalog`.
- A staged copy can run independently. For example, from the checkout root run `export ORRERY="$PWD"`, then `(cd "$out" && bash src/rebuild.sh audit)`. The `previews`, `scenes` and `review` stages need `ORRERY` pointing to a checkout with dependencies.
- Extra comparisons are optional. Set `WORK` to a collection with sibling captures under `environment/`, credited photographs under `00-research/analogues/` or earlier builds under `iterations/v*/`. Use `PASSES=v02,v04` to restrict the earlier builds. The four approved images suffice for a partial gallery via `"$PYTHON" -B "$out/src/gallery.py" "$out"`.

| Stage                            | What to inspect                                                                                           |
| -------------------------------- | --------------------------------------------------------------------------------------------------------- |
| `prepare`, `maps`, `audit`       | [Staging](prepare.py), [bake](maps.sh), [channel checks](verify.py), [all sixteen survey edges](joins.py) |
| `render`, `physical`             | Packed scene, final views at 3.2× relief, seven comparison views at 1×                                    |
| `reopen`, `edges`, `perspective` | Fresh process, decoded 16-bit render comparison, edge crops, additional perspectives                      |
| `previews`, `scenes`, `measure`  | [Material and app checks](scene-notes.md), startup and refinement, cost and image differences             |
| `plates`, `review`, `catalog`    | Comparison sheets, offline gallery and browser checks, `SHA256SUMS`                                       |

## Edit the globe

Open `blender/TRAPPIST-1d.blend`. Frame 1 shows the matched view. Timeline markers switch among 24 cameras. Use `blender/cameras.json` for the lighting and dimensions of each shot. For a 3:2 view, set the height to two thirds of the width. The solid preview shows color. Render with Cycles to see displacement and the local surveys.

Use the [geography controls](controls.md) to edit the 115 paths. A knot stores eastward offset from 90°W, latitude and angular half-width. Export a complete header from Blender and supply it as the second argument for a new build.

```sh
bash "$tool/rebuild.sh" "$HOME/OrreryArt/d-revision" "$out/revision/geography.hpp"
```

The importer preserves the layer names, fault IDs and stroke order. A moved landmark may also need changes to the local impact positions, survey centers and cameras. Guides update immediately when edited. Rebuilding applies the edit to the actual maps.

| Directory  | Dimensions   | Spacing near center | Field and atlas center          |
| ---------- | ------------ | ------------------- | ------------------------------- |
| `maps/`    | 16384 × 8192 | 1.93 km at equator  | Global, east positive, north up |
| `tile/`    | 4096²        | 391 m               | 1,600 km at 73.08°W, 4.69°N     |
| `crest/`   | 4096²        | 391 m               | 1,600 km at 82°W, 35.6°N        |
| `notch/`   | 4096²        | 88 m                | 360 km at 73.52°W, 5.32°N       |
| `outcrop/` | 4096²        | 73 m                | 300 km at 76°W, 1.54°N          |

Each master retains the binary field, float32 elevation TIFF in kilometres, 16-bit displacement, unlit sRGB albedo, eight masks, linear roughness and tangent normals. Decode height as `km = code × 40 / 65535 − 20` relative to the 5,026 km radius. The last two gnomonic surveys nest inside the wedge. Each blends into its parent from 38.5% to 49.5% of its full width measured from the center along either axis. Fine detail can change across this zone. Inspect the eastern edge in particular.

[Bake](bake.py) encodes 4× physical gradients in the OpenGL east, north, outward basis. [Blender](blender.py) uses 3.2× vertical relief for display and 1× for the physical comparison. The matched camera stands 4.3 radii from center at 44° phase with a 2.853° stellar disk. The [browser material](runtime.py) uses the global map alone and normal scale 1.6.

## Verify an independent bake

```sh
replica="$HOME/OrreryArt/d-replica"
THREADS=5 MAPS_ONLY=1 bash "$tool/rebuild.sh" "$replica"
"$PYTHON" -B "$tool/reproduce.py" "$out" "$replica"
RESUME=1 STAGES=catalog bash "$tool/rebuild.sh" "$out"
(cd "$out" && shasum -a 256 -c SHA256SUMS)
```

[Reproduction](reproduce.py) checks SHA-256 for 87 files and decodes all 74 image pairs, including the float TIFFs and 16-bit displacement maps. See `review/regeneration.json`. Use the same hardware, math libraries, compiler and package versions for a byte comparison. The generator compiles with native CPU optimizations and fast math. [Reopen](reopen.py) separately checks the packed channels and curve export and [compares](pixels.py) every 16-bit RGB sample of the matched render. Run `catalog` after gallery generation and after any subsequent changes to the build.
