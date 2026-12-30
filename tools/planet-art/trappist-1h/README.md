# TRAPPIST-1 h · The Missing Rim

[Art direction](../../../docs/planet-art/trappist-1h/README.md) · [Globe in Cycles](blend/README.md) · [Local spur](local/README.md) · [Orrery checks](viewer/README.md)

The younger impact cuts into a dark, older floor. Two small outcrops survive above it. In the west, three hollows interrupt the surviving rim. [The approved brief](../../../docs/planet-art/trappist-1h/approved/THE-MISSING-RIM.md) and [M1d](../../../docs/planet-art/trappist-1h/approved/M1d.png) establish the disk. [R2](../../../docs/planet-art/trappist-1h/approved/R2.png) guides the middle hollow. [L3](../../../docs/planet-art/trappist-1h/approved/L3.png) guides an independent close study of its fork. The terrain and deposits are speculative. The bake reads no illustration or rendered pixels.

## Rebuild the maps

Run from the repository root. Use a fresh absolute path outside the checkout. The reference platform used Apple silicon, Apple Clang 17 with C++17 and floating-point contraction disabled, CPython 3.12.12 and the [pinned packages](requirements.txt). Set `CXX` to choose a compiler. Allow 1 GiB of temporary space for a raw survey and about 220 MiB per release. The browser and image comparisons use Node 22 and the repository dependencies.

```sh
tool=tools/planet-art/trappist-1h
work="$(mktemp -d)"
uv venv --python 3.12.12 "$work/env"
export PYTHON="$work/env/bin/python"
uv pip install --python "$PYTHON" -r "$tool/requirements.txt"
"$PYTHON" -B "$tool/test_pipeline.py" -v
export RELEASE="$work/release"
"$PYTHON" -B "$tool/rebuild.py" "$RELEASE" --threads 6
"$PYTHON" -B "$tool/test_pipeline.py" -v
"$PYTHON" -B "$tool/verify.py" "$RELEASE" > "$work/verified.json"
"$PYTHON" -B "$tool/validation.py" "$RELEASE" > "$work/surface.json"
"$PYTHON" -B "$tool/shadows.py" "$RELEASE" "$work/shelter.json"
```

- [Tests](test_pipeline.py) check approved inputs, projection, control export, malformed edits, seam and pole sampling and the shipped JPEGs. Setting `RELEASE` adds a comparison of the full build and a horizon test across all four charts.
- [Verification](verify.py) checks all 34 files against the [recorded SHA-256 values](reference.json). They include the digests of all four raw grids in `fields.json`. It also checks the three selected `web/lean` textures against the shipped images and [attribution records](../../../assets/attribution.json). After `pnpm build`, add `--dist dist` to verify the built JPEGs and three 512 × 256 startup PNGs.
- [Surface measurements](validation.py) report wrap differences, the height mismatch and added slope at the four edges of the regional blend, and compression errors. [Shelter measurements](shadows.py) sample great-circle profiles every 500 m out to 88 km along seven bearings covering the modeled star. A cell passes when the lowest sampled horizon exceeds the upper stellar edge. This estimates shelter from direct light. It cannot establish temperatures or whether ice could persist.
- For an independent build, run `"$PYTHON" -B "$tool/rebuild.py" "$work/copy" --threads 5 --against "$RELEASE" --report "$work/repeat.json"`. Expect `34 26 True` for 34 identical files including 26 images compared again as decoded pixels. Compilers, CPU architectures, math libraries and codecs can change exact hashes. Keep all renders and reports outside the release.

## Edit the terrain

[Controls](controls.py) project hand-placed landmarks onto a 4,817 km sphere. Coordinates in `controls.json` are east longitude and north latitude in degrees. Preserve path identity, order, kind and closure. Move points, change strengths or adjust widths in km. A crater uses one center point and its width is a radius. To regenerate an edited copy, add `--controls "$work/edited.json"` to a new build. The [guide curves](blend/README.md#edit) offer a graphical editor.

[Terrain](terrain.cpp) combines the designed basins with [seeded impacts](impacts.hpp), excavates hollows and narrows candidate deposits by local relief. The far side has two lobes of a sunken basin separated by a low saddle. [Packing](bake.py) derives heights, tangent gradients, unlit sRGB color and linear roughness from the same samples.

| Chart  | Grid        | Sampling and extent                                                                               |
| ------ | ----------- | ------------------------------------------------------------------------------------------------- |
| maps   | 8192 × 4096 | Four samples, north-up equirectangular, longitude seam at ±180°, 3.69 km per texel at the equator |
| region | 4096 × 4096 | Four samples, 1,500 km gnomonic chart at 83.6° W, 0.3° N, 366 m at center                         |
| upper  | 1280 × 1280 | Center samples, 500 km at 80.6° W, 9.3° N                                                         |
| south  | 1280 × 1280 | Center samples, 440 km at 83.8° W, 10.1° S                                                        |

The last two surveys support the shelter test. Each chart encodes height in meters as `16384 × (code / 65535 − 0.5)`. Tangent normals use east, north and outward axes and 4× gradient gain. The RGB layers in `layers.png` are screened frost, exposed wall and old floor. [Runtime export](runtime.py) wraps longitude during filtering, renormalizes normals and applies a uniform per-channel color curve for the scene lighting. The rich set doubles each dimension of the shipped lean set.

## Compare the disk

After the [Cycles](blend/README.md) and [browser](viewer/README.md) runs, register their matched frames at M1d’s fitted center and diameter. [Registration](register.mjs) averages in linear light. The analysis then finds the best local shift within ten pixels at six landmarks.

```sh
node "$tool/register.mjs" "$work/cycles/matched.png" "$work/material/matched.png" "$work/plates"
"$PYTHON" -B "$tool/validation.py" "$RELEASE" --registered "$work/plates" > "$work/registration.json"
```
