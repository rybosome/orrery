# TRAPPIST-1 f · The Offset

[Approved art and brief](../../../docs/planet-art/trappist-1f/README.md) · [Browser comparison](viewer/README.md)

The [45 guide curves](controls.py) place the ice, including the Crown and Keel plates at the bend. The generator projects hand-placed landmarks through the matched camera and evaluates [one terrain model](terrain.cpp) over the whole sphere. The studies guide the composition. The generator reads no reference imagery.

## Rebuild and verify the maps

Run from the repository root. The reference build used Apple Clang 17 with C++17 and floating-point contraction disabled, CPython 3.12.12 and the [pinned packages](requirements.txt). Set `CXX` to select a different compiler. Different math libraries, architectures and image encoders can change the bytes.

```sh
tool=tools/planet-art/trappist-1f
work="$(mktemp -d)"
python3.12 -m venv "$work/venv"
export PYTHON="$work/venv/bin/python"
"$PYTHON" -m pip install -r "$tool/requirements.txt"
"$PYTHON" -B "$tool/test_pipeline.py"
```

The tests use the published textures and a small C++ probe. For a quick geometry pass, run `"$PYTHON" -B "$tool/bake.py" "$work/draft" --sizes 4096 2048 1536 --samples 1`.

Allow about 5 GiB for each full bake plus space for renders. Supply a new absolute output path outside the checkout. Keep reports alongside the bake so they stay out of the file comparison.

```sh
THREADS=9 bash "$tool/rebuild.sh" "$work/release"
"$PYTHON" -B "$tool/verify.py" "$work/release"
"$PYTHON" -B "$tool/audit.py" "$work/release" > "$work/terrain.json"
"$PYTHON" -B "$tool/reproduce.py" "$work/release" > "$work/reproduction.json"
```

- [Verify](verify.py) checks the selected 4K and 2K candidates, their copies in `web/lean` and the three public files against [the recorded SHA-256 values](../../../assets/attribution.json). It also checks encoding, channel layout and resolution. The shipped maps total 1,792,364 bytes.
- [Audit](audit.py) checks wrap and pole continuity, signed height precision, tangent normals, survey transitions and export error.
- [Reproduce](reproduce.py) runs a second full bake in a temporary directory. It compares 38 files by content and decodes all 30 images for a separate pixel check. Pass a second bake directory as the final argument to compare two existing builds.

### Surface data

Each texel averages four rotated samples. The global map runs east from 180° W, north at the top. The two local surveys use gnomonic projection in the same body coordinates.

| Folder | Pixels         | Center                | Central spacing |
| ------ | -------------- | --------------------- | --------------- |
| `maps` | 12,288 × 6,144 | 0°, 0°                | 3.407 km        |
| `step` | 4,096 × 4,096  | 46.33° W, 5.397° N    | 1.489 km        |
| `edge` | 6,144 × 6,144  | 47.3878° W, 6.0003° N | 195.3 m         |

In each folder, `field.bin` stores nine interleaved little-endian float32 values per texel in row order. The first three are sRGB code values, followed by signed elevation in meters and roughness. The last four are fracture, crushed ice, rock and recent cut weights, also stored as RGBA in `events.png`. The 16-bit height map spans ±2,048 m about a sphere of radius 6,664 km. The linear normal maps encode east, north and outward components with 10× slope gain. Cycles compensates for that gain.

[Runtime export](runtime.py) filters across the longitude seam, renormalizes normals and rounds roughness to multiples of five. It writes 2K, 4K, 8K, mixed and lean candidates. Only lean ships, with 4K unlit sRGB color and 2K linear normals and roughness. The local surveys and displacement are for Cycles.

## Rebuild and edit the Cycles globe

Use Blender 5.3.1 and the repository's Node dependencies (`pnpm install --frozen-lockfile`). Set `BLENDER` to the executable. The scripts use background processes, isolated home directories and disabled auto-execution. They default to CPU rendering. Set `DEVICE=METAL` on a compatible Mac for the reference globe workflow.

```sh
export BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
bash "$tool/blend/render.sh" "$work/release" "$work/quick" 720 4 matched,region,edgeLow
bash "$tool/blend/portfolio.sh" "$work/release" "$work/frames"
node "$tool/blend/register.cjs" docs/planet-art/trappist-1f/approved/O2c.png \
  "$work/frames/matched.png" > "$work/registration.json"
```

The portfolio packs 12 maps in `TRAPPIST-1f.blend`, renders at physical relief, reopens the file and checks its maps, cameras, controls and rendered pixels. Selected views in `enhanced/` use 2.5× relief. Pass a matched browser PNG as a third argument to [registration](blend/register.cjs) to include it in the O2c comparison. GPU renders can vary slightly.

Frame 1 looks north-up from 4.3 radii at 52.145916° W on the equator, with a 1.65266° star at 0.145916° W. Use the timeline markers and [station list](views.json) to inspect the hemisphere, poles, seam and both survey boundaries. Move the Sun to relight the surface. Change the globe's `height_gain` property to adjust relief and slopes together.

To edit the geography, reveal **Ice geography**, move curve knots in Edit Mode and save a copy as `$work/edited.blend`. Preserve IDs, order and closed loops. Adjust `width_km` and `strength` on the objects as needed. Export the guides and rebake to see the changes.

```sh
"$BLENDER" -b --factory-startup --disable-autoexec "$work/edited.blend" \
  --python-exit-code 1 -P "$tool/blend/guides.py" -- --export "$work/edited.json"
bash "$tool/rebuild.sh" "$work/edited-release" "$work/edited.json"
```

## Rebuild the pressure ridge

The [local study](ridge/model.py) interprets L1 at meter scale. It has no fixed location on the globe. Its slabs and fragments overlap within the pile, and its open meshes are designed for the three above-surface views. The matched view spans 182 m at center. The overhead and reverse-light views use the same geometry.

```sh
DEVICE=CPU bash "$tool/ridge/build.sh" "$work/ridge"
DEVICE=CPU VIEWS=matched bash "$tool/ridge/build.sh" "$work/ridge-second"
FRESH="$work/ridge-second" bash "$tool/ridge/check.sh" "$work/ridge"
```

The checker reopens `Pressure-ridge.blend`, checks dependencies and camera footprints, traces the crosscut with rays and compares frame 1 in linear RGB to both the saved and independently rebuilt renders. See `$work/ridge/validation.json`.
