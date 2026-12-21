# Rebuild The Broken Collar

[Production notes and review plates](../../../docs/planet-art/kepler-47c/README.md) · [Saved views](../../../custom-kernels/kepler-47/README.md) · [Approved studies](../../../docs/planet-art/kepler-47c/approved/record.json)

## Bake and reopen

Run from the root of the checkout. The recorded builds used macOS arm64, Apple Clang 21.0.0, CPython 3.12.12, Blender 5.3.1, Node 22.23.5 and the repository’s Corepack pin. Keep the two runs in separate fresh external directories. Floating point, image codecs and Cycles can vary across platforms.

```sh
t=tools/planet-art/kepler-47c
mkdir -p "$HOME/OrreryArt"
work=$(mktemp -d "$HOME/OrreryArt/collar.XXXXXX")
uv venv --python 3.12.12 "$work/env"
py="$work/env/bin/python"
uv pip install --python "$py" -r "$t/requirements.txt"
blender_bin=/Applications/Blender.app/Contents/MacOS/Blender

for run in first second; do
  out="$work/$run"
  mkdir "$out"
  c++ -O3 -std=c++17 -ffp-contract=off -pthread "$t/weather.cpp" -o "$out/weather"
  "$out/weather" 8192 > "$out/master.raw"
  "$out/weather" 4096 survey > "$out/survey.raw"
  "$py" "$t/pack.py" "$out"
done

a="$work/first"
b="$work/second"
"$blender_bin" -b --factory-startup -t 12 --python-exit-code 1 -P "$t/studio.py" -- "$a" \
  study neutral desktop-daylight narrow-daylight approach gap tips tips-upper tips-lower \
  along across raking along-triple skim skim-triple quarter reverse far north south seam stitch crescent

cp "$a/The Broken Collar.blend" "$b/"
"$blender_bin" -b "$b/The Broken Collar.blend" -t 12 --python-exit-code 1 -P "$t/studio.py" -- "$b" \
  study neutral desktop-daylight tips along along-triple
"$py" "$t/verify.py" "$a" "$b"
for channel in 2048-color.jpg 2048-optics.png crossing.png; do
  file="kepler-47c-$channel"
  cmp "$a/$file" "public/static/textures/planets/$file"
done
```

The four images are packed. The second Blender process needs only the project and station script. To test independence from the masters, open a copy in a third empty directory. **F12** starts with the desktop light and camera. Under **Scene → Custom Properties** change `deck_gap_km` to move the violet deck. In **Pearl shelves → Shader Editor** adjust **Pearl to frost** and **Crest rise in radii**. The driver for the haze uses the radius in kilometres. The source in the Text Editor is a snapshot. Edit and rebake the checked-in version to propagate changes into both renderers.

## Change the weather

- [weather.h](weather.h) holds the two guides in a north-up drawing plane, the eight edge rotations, the dimensions of the exposed strip, the seed and the survey centre. A station gives the distance from the left and top edges, a falloff width and a fraction of overhead cover. At an eye distance of 4.3 radii the disk has a radius of 575.85 drawing units. Increasing longitude moves right. The projection of the front hemisphere fades out before the limb.
- [weather.cpp](weather.cpp) evaluates the guides on a unit sphere with +X on the prime meridian and +Z north. The same advected coordinates carry the lower pigment, opacity, folds and strands. The far-side fan has its own analytic shape. The output stream has six unsigned bytes per texel, west to east with the north row first. The first three store sRGB, the last three store linear cover, brightness and fractional rise. No concept images are read.
- [pack.py](pack.py) reduces the haze in linear light and averages the data channels directly. It also keeps both full-resolution fields in the local survey. For the browser the slowly changing lower layer comes from the global JPEG even under the inset. Moving the survey requires updating the mesh knots and node offset in [studio.py](studio.py), the renderer centre in [kepler47.ts](../../../src/scenes/kepler47.ts) and the survey tests together.
- [poses.json](poses.json) gives the scene-frame eye in radii, XYZW camera rotation, light and viewport at ET 358516866.2. The station builder rotates eye, camera and light together into the body frame. Each camera stores a light direction and dimensions. Blender Standard uses +0.47 EV, or +1.05 EV for the raking and skim stations. The triple controls change only the lower radius.
- [verify.py](verify.py) checks raw fields, exports, six decoded renders, relative shelf heights and opposite ends, continuous passage, four joins, seam, poles and exact filtering of the linear fields. The SHA-256 prefixes of `master.raw` and `survey.raw` are `fe985009e4c42f44` and `aaf0c645611dbee0`. The attribution manifest records the runtime hashes.

## Reproduce the viewer review

```sh
corepack pnpm install --frozen-lockfile
corepack pnpm exec playwright install chromium
corepack pnpm run build
corepack pnpm preview --host 127.0.0.1 --port 5510 --strictPort
```

In a second shell with the variables above, use the normal production route.

```sh
base=http://127.0.0.1:5510
node scripts/check-hosted-routes.mjs "$base"
node "$t/capture.mjs" "$base" "$work/viewer"
node "$t/plates.mjs" "$a" "$work/viewer" "$work/plates"
```

Check the ungraded PNGs and the network entries in `captures.json`. The final four isolated tabs block or delay one texture. All other tabs use the regular viewer with its postprocessing and default settings. For the size comparison use `short` as a third capture argument. In a separate scratch checkout replace the contents of the two 2048 files with their 4096 versions, retaining the paths and identical inset. Run `corepack pnpm run sync:backend-wasm-assets`, `corepack pnpm exec vite build` and preview on another port. This tests both Vite mip chains without registering the losing pair for distribution.

When changing artwork, update the attribution records and run `corepack pnpm assets:credits`, then `assets:check`, `format:check`, `lint`, `typecheck`, `test`, `build` and `e2e` with the same package manager. The committed screenshot references target Linux.
