# Rebuild The Bend

[Production notes and review plates](../../../docs/planet-art/kepler-47d/README.md) · [Saved views](../../../custom-kernels/kepler-47/README.md) · [Approved studies](../../../docs/planet-art/kepler-47d/approved/record.json)

## Bake and reopen

Run from the root of the checkout. The recorded builds used macOS arm64, Apple Clang 21.0.0, CPython 3.12.12, Blender 5.3.1, Node 22.23.5 and the repository’s Corepack pin. Keep the two runs in separate fresh external directories. Floating point, image codecs and Cycles can vary across platforms.

```sh
t=tools/planet-art/kepler-47d
mkdir -p "$HOME/OrreryArt"
work=$(mktemp -d "$HOME/OrreryArt/bend.XXXXXX")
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
  study neutral desktop-daylight narrow-daylight approach bend junction junction-upper junction-lower \
  along across along-triple quarter reverse far north south seam crescent

cp "$a/The Bend.blend" "$b/"
"$blender_bin" -b "$b/The Bend.blend" -t 12 --python-exit-code 1 -P "$t/studio.py" -- "$b" \
  study neutral desktop-daylight junction along along-triple
"$py" "$t/verify.py" "$a" "$b"
for channel in 2048-color.jpg 2048-optics.png crossing.png; do
  file="kepler-47d-$channel"
  cmp "$a/$file" "public/static/textures/planets/$file"
done
```

The four images are packed. The second Blender process needs only the project and station script. To test independence from the masters, open a copy in a third empty directory. **F12** starts with the desktop light and camera. Under **Scene → Custom Properties** change `deck_gap_km` to move the slate deck. In **Wind lanes → Shader Editor** adjust **Pearl to honey** and **Crest rise in radii**. The driver for the haze uses the radius in kilometres. The source in the Text Editor is a snapshot. Edit and rebake the checked-in version to propagate changes into both renderers.

## From a guide to a bank

- [weather.h](weather.h) contains the seed and tapered paths. Place knots in the D3b-3 frame, with centre (622, 624), radius 591, east right and south down. Each knot has a half-width and relative strength. End at strength zero for a filament that disappears. The observer sits at 4.3 radii. The sampler projects a direction into this frame to evaluate curves. It never reads a study image.
- [weather.cpp](weather.cpp) uses +X at zero longitude, +Y at 90° east and +Z north. Equirectangular texel centres go west to east, north to south. Broad shear stretches the slate haze. Six successively smaller displacements disturb it in Cartesian coordinates. Vary the narrow strands with distance to a spline. Increase `billows` at a wall and vary the path widths to collect overlapping crowns in the south. The 17, 6.7 and 2.44 pixel spacings correspond to about 1,020, 400 and 150 km near the subobserver point. Strength, overlap and fine noise drive separate coverage and rise. An independent meander curls around a hollow on the back. The noise converges to one value at each pole.
- [pack.py](pack.py) reads six bytes per sample. The first three are sRGB lower color and the next three are linear coverage, brightness and rise. Average color in linear light and scalar data by area. Both regions use the same weather function. The survey runs from 2° W to 30° E and 22° S to 6° S. Fade by the greater absolute offset from its centre, in fractions of the full width and height. Smoothstep from 0.39 to 0.49 leaves a global border on every edge.
- [studio.py](studio.py) builds a closed upper shell with extra vertices under the survey and uses real displacement. The named cameras store their light vector and resolution. [poses.json](poses.json) records the sight lines and XYZW camera rotations at ET 358516866.2 in the scene frame. The script rotates the eye, key and camera together into the body frame. The two low stations use +1.05 EV and the rest +0.22 EV in Blender Standard. The threefold separation test keeps the low camera, light, relief and exposure fixed.
- [verify.py](verify.py) compares both raw hashes, lossless master fields, both runtime candidates and survey, six decoded renders, four margins, signed landmarks, wrap, polar spread and filtered optical fields. The recorded SHA-256 hashes start with `5c366e15a6b705a2` for master.raw and `6ade46e6a2067783` for survey.raw. The attribution manifest pins the shipping files.

## Reproduce the viewer review

```sh
corepack pnpm install --frozen-lockfile
corepack pnpm exec playwright install chromium
corepack pnpm run build
corepack pnpm preview --host 127.0.0.1 --port 5494 --strictPort
```

In a second shell with the variables above, use the normal production route.

```sh
base=http://127.0.0.1:5494
node scripts/check-hosted-routes.mjs "$base"
node "$t/capture.mjs" "$base" "$work/viewer"
node "$t/plates.mjs" "$a" "$work/viewer" "$work/plates"
```

Check the ungraded PNGs and the network entries in `captures.json`. The final four isolated tabs block or delay one texture. All other tabs use the regular viewer with its postprocessing and default settings. For the size comparison use `short` as a third capture argument. In a separate scratch checkout replace the contents of the two 2048 files with their 4096 versions, retaining the paths and identical inset. Run `corepack pnpm run sync:backend-wasm-assets`, `corepack pnpm exec vite build` and preview on another port. This tests both Vite mip chains without registering the losing pair for distribution.

When changing artwork, update the attribution records and run `corepack pnpm assets:credits`, then `assets:check`, `format:check`, `lint`, `typecheck`, `test`, `build` and `e2e` with the same package manager. The committed screenshot references target Linux.
