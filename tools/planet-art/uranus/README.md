# Uranus v02 · Northern spring

[Rings v01 · profiles and cameras](rings/README.md) · [Approved views and evidence](../../../docs/planet-art/uranus/README.md) · [Blender](studio/) · [Release hashes](manifest.json) · [Shipped maps](../../../public/static/textures/planets/uranus-2022)

## Rebuild and verify

The viewer ships three weather maps. Rebuilding them requires a little-endian machine, a C++17 compiler with thread support and the project's Node dependencies. The generator runs offline. From the checkout root after `pnpm install --frozen-lockfile`, run the following commands.

```sh
work=$(mktemp -d)
(
  set -e
  node tools/planet-art/uranus/release.mjs "$work"
  for tier in preview medium full
  do
    cmp "$work/$tier.png" "public/static/textures/planets/uranus-2022/$tier.png"
  done
)
```

Choose an empty directory outside the checkout. [The release script](release.mjs) compiles [fields.cpp](fields.cpp) with `c++` (or the executable named by `CXX`). It leaves the 128 MiB `master.f32`, three PNGs and a measured `manifest.json` there. The [reference manifest](manifest.json) supplies the packing constants and expected results. The script checks each PNG round trip and fails if the float master, file hashes, decoded pixels or measurements differ. The final `cmp` loop independently checks the shipped files.

The verified build used Apple silicon, macOS 26.6.2, Apple Clang 17.0.0 (1700.6.4.2), Node 22.17.0 with zlib 1.3.0.1-motley-780819f and pngjs 7.0.0. Floating-point contraction is disabled. Other math libraries can change the float master. Other compression libraries can change PNG bytes while leaving the decoded pixels identical. Compare the SHA-256 values in `master`, `textures.*.sha256` (PNG bytes) and `textures.*.decoded` (row-major RGBA8 with opaque alpha) to locate a difference.

## Field layout

The master holds 4096 × 2048 samples, north to south, increasing eastward from −180° to +180° in the body frame. Samples lie at pixel centers except that the first and last rows share a single value at each pole. Each sample holds four consecutive little-endian float32 values without a header.

| Field        | Meaning                                             | Web encoding                                              |
| ------------ | --------------------------------------------------- | --------------------------------------------------------- |
| Displacement | Offset added to planetographic latitude in degrees  | R = round(64 × value) + 128                               |
| Texture      | Signed contrast including the C22b polar boundary   | G = round(1536 × value) + 128                             |
| Plumes       | Relative cloud strength                             | B = round(176 × value)                                    |
| Hood         | Fraction of northern haze at the displaced latitude | Evaluated in the [shader](../../../src/scene/uranus.glsl) |

Each tier averages square blocks directly from the float master before rounding. Preview uses 16 × 16 blocks, medium 4 × 4 and full 2 × 2. The PNGs contain linear RGB data. The manifest measures RMS and peak rounding errors in field units and estimates RGBA8 memory through the 1 × 1 mip level.

In `Weather`, the two cloud sites use approximate centers from the 10 November 2022 OPAL B rotation. Cloud shapes, fine streaks and the unseen southern weather are illustrative. The polar boundary follows the local displacement around 45° N. The fields stay fixed as the clock advances. The viewer computes lighting and limb response separately.
