# TRAPPIST-1 g · The Comb

[Approved studies and brief](../../../docs/planet-art/trappist-1g/README.md) · [Cycles globe](blend/README.md) · [Local ice margin](margin/README.md) · [Browser validation](viewer/README.md)

The hooked spur, narrowing chain of summits and spreading ice fan share [one spherical terrain model](terrain.cpp). It covers the quiet upper snowfield, the far side and both detailed surveys. [C3b](../../../docs/planet-art/trappist-1g/approved/C3b.png) supplies the composition and rock outlines. [R1](../../../docs/planet-art/trappist-1g/approved/R1.png) guides the confluence. [L1](../../../docs/planet-art/trappist-1g/approved/L1.png) guides a separate close study of the contact. The model produces its own reflectance, heights and slopes. The geography is speculative.

## Rebuild and verify the maps

Start at the repository root. The reference build used arm64 CPython 3.12.12, [pinned packages](requirements.txt), Apple Clang 17 with C++17 and floating-point contraction disabled, and Node 22 with pngjs 7. Set `CXX` to choose a different compiler. Different architectures, math libraries or image encoders can change the output bytes.

```sh
pnpm install --frozen-lockfile
tool=tools/planet-art/trappist-1g
work="$(mktemp -d)"
python3.12 -m venv "$work/venv"
export PYTHON="$work/venv/bin/python"
"$PYTHON" -m pip install -r "$tool/requirements.txt"
"$PYTHON" -B "$tool/test_pipeline.py" -v
```

The first test run checks the three approved images, traces the [outlines](shorelines.json) again with [trace.cjs](trace.cjs), exercises guide editing and samples the C++ surface at both poles and the wrap meridian. The drainage test runs after a full bake. For a quick geometry check, run `"$PYTHON" -B "$tool/bake.py" "$work/draft" --sizes 4096 2048 1536 --samples 1`.

Allow about 5 GiB for the release and 4 GiB of temporary space during the independent rebuild. Keep renders and reports outside the bake directory. Use a fresh absolute path outside the checkout for each build.

```sh
export RELEASE="$work/release"
THREADS=9 bash "$tool/rebuild.sh" "$RELEASE"
"$PYTHON" -B "$tool/test_pipeline.py" -v
"$PYTHON" -B "$tool/verify.py" "$RELEASE" > "$work/selected.json"
"$PYTHON" -B "$tool/audit.py" "$RELEASE" > "$work/audit.json"
"$PYTHON" -B "$tool/drainage.py" "$RELEASE" 5 > "$work/flow.json"
THREADS=6 "$PYTHON" -B "$tool/reproduce.py" "$RELEASE" > "$work/rebuild.json"
```

- [verify.py](verify.py) checks dimensions, encoding and SHA-256 across the single-resolution candidates, `web/lean`, the shipped files and [attribution](../../../assets/attribution.json). The 4K albedo and 2K normal and roughness maps total 2,721,807 bytes.
- [audit.py](audit.py) checks geometry, survey joins, poles, longitude wrap and encoding errors. [drainage.py](drainage.py) samples all twelve stream paths at about 5 km intervals. Inspect the sampled heights and rock exposure after changing the ice network.
- [reproduce.py](reproduce.py) rebuilds in temporary storage and compares all 40 data files by SHA-256, including decoded samples for all 30 images. It removes each temporary raw field after recording its digest. Pass a second complete release as another argument to compare two existing builds. The compiled executable is excluded.

## Change the geography

[controls.py](controls.py) casts sketch rays onto a 7,204 km sphere from 4.3 radii at 50.91032° W. The resulting `controls.json` stores east longitude and north latitude in degrees. It contains 200 closed outlines and 41 open paths. The normal bake reads the saved vectors and requires no image inputs.

Edit a copy of the controls or [export guides from Blender](blend/README.md#editing-the-terrain). Preserve identifiers, order, types and closure. Keep closed outlines inside the contact chart from 99° W to 31° E and 31° S to 64° N. Adjust widths and strengths on open paths. Check the prescribed endpoint heights in `controls.py` when moving a junction. Run `bash "$tool/rebuild.sh" "$work/edited-release" "$work/edited.json"` to rebuild the revision.

[surface.py](surface.py) fits the ice datum to descending profiles and sparse accumulation heights in Cartesian coordinates. Four rotated samples per texel resolve the folded rock, carved walls and snow. [bake.py](bake.py) computes east and north slopes with latitude convergence and the tangent-chart Jacobian. [runtime.py](runtime.py) wraps longitude during downsampling and normalizes the filtered normals.

| Chart  | Samples        | Coverage                                     |
| ------ | -------------- | -------------------------------------------- |
| maps   | 12,288 × 6,144 | Global equirectangular, north up             |
| region | 4,096 × 4,096  | 7,200 km tangent plane at 66.8° W, 14.5° S   |
| hook   | 5,120 × 5,120  | 1,350 km tangent plane at 78.06° W, 13.71° S |

## Inspect the result

Follow the [globe instructions](blend/README.md) for a packed Blender scene, [local instructions](margin/README.md) for the separate low-light mesh and [browser instructions](viewer/README.md) for Orrery. The globe and browser use [the same camera stations](views.json). [register.cjs](register.cjs) compares the matched frames against C3b. It reports median colors and local shifts around selected landmarks. Pass the browser frame as the optional third image.

```sh
node "$tool/register.cjs" docs/planet-art/trappist-1g/approved/C3b.png \
  "$work/frames/matched.png" "$work/material/matched.png" > "$work/registration.json"
```
