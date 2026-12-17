# TRAPPIST-1 c · The Crossing

The [approved globe and regional study](../../../docs/planet-art/trappist-1c/README.md) set the visual target. [Terrain](terrain.cpp), [directed faults](folds.hpp) and [impact history](impacts.hpp) construct the surface from spherical geometry. The images enter the review stage only. The 4K material in [Orrery](../../../src/scenes/trappist1.ts) is the shipping version.

## Rebuild from this checkout

Run these commands from the repository root with a fresh **absolute** output path outside the checkout. Budget at least 8 GB of free space per full build. The reference build used Apple Silicon, 24 GB of unified memory, Apple Clang 17, Python 3.12 and Blender 5.3.1 on CPU. The terrain files use little-endian float32 heights.

```sh
tool=tools/planet-art/trappist-1c
venv="$HOME/.venvs/orrery-c"
python3.12 -m venv "$venv"
export PYTHON="$venv/bin/python"
"$PYTHON" -m pip install -r "$tool/requirements.txt"
"$PYTHON" -B "$tool/test_pipeline.py"
out="$HOME/OrreryArt/c-crossing"
MAPS_ONLY=1 bash "$tool/rebuild.sh" "$out"
```

That samples the full global terrain, all three local surveys and both runtime sizes, then checks the results. A full build also needs FFmpeg, Node 22, the checkout’s installed pnpm dependencies and Playwright Chromium. Run `pnpm exec playwright install chromium --only-shell` once if needed. Set `BLENDER` to the executable path when `blender` is outside your PATH.

```sh
RESUME=1 bash "$tool/rebuild.sh" "$out"
```

Open `review.html` in the output folder. To run the entire sequence in one command, omit `MAPS_ONLY` and `RESUME` for a fresh destination. The complete build is independent of b’s external art directory.

- Override `CXX`, `PYTHON`, `BLENDER` and `NODE` for tool locations. `THREADS` defaults to 12 and `BLENDER_THREADS` to 10.
- Each build copies its source, geography and comparison images to the destination. Resume expects the same source and visual settings. See `src/settings.txt` in the build. Pick a fresh destination for an edit.
- On resume, use `STAGES="blender reopen scales"`, `STAGES="preview startup pair"` or `STAGES=review` to select work. See `bash "$tool/rebuild.sh" --help`. Completed steps are skipped. Explicitly selecting `verify`, `reopen` or `review` repeats that step. The final review needs completed Blender and web captures.
- Set `B_PRODUCTION` to a completed [b build](../trappist-1b/README.md) with its packed scene and both export sizes to compare the planets at the same phase. The pair stage loads b in a separate process and writes only to c’s build.
- Set `WORK` to a folder of earlier `v01`, `v02` and similar builds to include their matched and regional images. Select specific passes with `PASSES=v01,v03`. Without these inputs the gallery uses the approved pair and new renders.

## Edit and inspect

Open `blender/TRAPPIST-1c.blend`. Frame 1 is the matched view. The timeline holds 20 camera stations. Two additional review renders isolate clay relief and unlit albedo. Follow the [controls guide](controls.md) to edit and export the 113 spherical paths. An exported header goes into a new build. [Preparation](prepare.py) accepts only literal knot edits with the original layers, fault IDs and ordering.

```sh
bash "$tool/rebuild.sh" "$HOME/OrreryArt/c-revision" "$HOME/OrreryArt/edits/geography.hpp"
```

The radius is 6,995 km. The atlas is north up with east-positive longitudes from −180° to +180°. Editable offsets start at 90°W. The matched camera faces that meridian at a distance of 4.3 radii with a 39° phase. The scene applies 51° of eastward alignment. Cycles uses 3.5× vertical relief in the portfolio. The scales stage repeats four views at 1× and 3.5× to isolate that choice.

| Output   | Resolution   | Central spacing         | Coverage                   |
| -------- | ------------ | ----------------------- | -------------------------- |
| `maps/`  | 16384 × 8192 | 2.683 km at the equator | Globe                      |
| `crest/` | 4096²        | 635 m                   | 2,600 km at 115°W, 16°N    |
| `tile/`  | 4096²        | 317 m                   | 1,300 km at 83.4°W, 0.28°S |
| `notch/` | 4096²        | 73 m                    | 300 km at 82.9°W, 0.6°S    |

All four grids preserve `surface.bin`, `elevation-km.tif`, `height.png`, eight overlapping masks, unlit sRGB albedo, tangent normals and linear roughness. Decode the unsigned displacement code as `km = code × 40 / 65535 − 20`. Normal maps encode 4× physical gradients in the east, north, outward basis. The smallest survey adds [secondary impacts and broken rock](fragments.hpp) below the larger grid’s resolution. Compare its feathered edges at the 500 km Junction station. The 175 km Notch shot shows the finer sampling.

## Check the shipping material

```sh
node "$tool/preview.mjs" --maps "$out/web/4k" --out "$out/scene-check" \
  --blender --warm --views matched,focus,far,north,south,distant
node "$tool/preview.mjs" --maps "$out/web/4k" --out "$out/startup-check" \
  --blender --warm --startup --views matched,focus,distant
```

[Preview](preview.mjs) drives the checkout’s material viewer in an isolated temporary copy. The neutral profile preserves its ordinary lighting. `--warm` imports the TRAPPIST-1 light and c’s high-detail sampling, twilight and night settings. `--startup` runs [Orrery’s mip builder](../../../scripts/planet-mips.mjs) on the same files before previewing the initial frame. Compare both endpoints and check the [real scene and restored share link](../../../docs/scene-authoring.md) separately.

The approved 4K set transfers about 16.35 MB. Use white texture tint, normal scale 1.75 and roughness 1. The 66.50 MB 8K export provides more regional detail in direct preview. Both 8K JPEGs exceeded the startup decoder’s memory budget in testing. The 4K set passed. Neither runtime size includes displacement or the local surveys.

## Validate a build

- `checks.json` records map dimensions, quantization, seam and polar checks, independent tangent directions and texture hashes. `slopes.log` summarizes physical slopes. `review/registration.json` compares the 300 km inset against the 1,300 km field, including their transition.
- The reopen stage starts a fresh process, checks all 24 packed maps, exports the embedded geography and renders frame 1 again. `review/pixels.json` compares decoded 16-bit RGB pixels. `review/color.txt` gives reference swatches. Inspect the [full review set](../../../docs/planet-art/README.md) at both native resolution and thumbnail size.
- To check repeatability, run a second independent bake with the same visual settings and compare all 68 files. These commands write only to the external builds. The manifest check is optional. Compiler, CPU and rendering differences can affect exact samples across machines.

```sh
replica="$HOME/OrreryArt/c-repeat"
THREADS=5 MAPS_ONLY=1 bash "$tool/rebuild.sh" "$replica"
"$PYTHON" -B "$tool/reproduce.py" "$out" "$replica"
"$PYTHON" -B "$tool/audit.py" "$out" --manifest
(cd "$out" && shasum -a 256 -c SHA256SUMS)
```
