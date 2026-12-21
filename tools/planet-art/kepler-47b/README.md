# The Window · Kepler-47 b

[Art direction and review](../../../docs/planet-art/kepler-47b/README.md) · [Scene and saved views](../../../custom-kernels/kepler-47/README.md)

## Rebuild

Run from the root of the checkout. The recorded builds used macOS arm64, Apple Clang 21.0.0, CPython 3.12.12, Blender 5.3.1, Node 22.23.5 and the repository’s Corepack pin. Keep the two runs in separate fresh external directories. Floating point, image codecs and Cycles can vary across platforms.

```sh
t=tools/planet-art/kepler-47b
work=$(mktemp -d "$HOME/OrreryArt/window.XXXXXX")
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
  neutral desktop-daylight desktop-arrival narrow-daylight narrow-arrival window \
  approach crossing crossing-upper crossing-lower raking raking-triple \
  quarter reverse far north south seam
cp "$a/The Window.blend" "$b/"
"$blender_bin" -b "$b/The Window.blend" -t 12 --python-exit-code 1 -P "$t/studio.py" -- "$b" \
  neutral desktop-daylight crossing raking raking-triple
"$py" "$t/verify.py" "$a" "$b"
for channel in 2048-color.jpg 2048-optics.png crossing.png; do
  file="kepler-47b-$channel"
  cmp "$a/$file" "public/static/textures/planets/$file"
done
```

The second render directory needs only the blend and station script. The first pass packs all four maps, embeds a copy of the source as text and leaves the daylight camera active. F12 renders the current view. Change **Scene → Custom Properties → deck_gap_km** to move the teal shell. Change **Ivory to apricot** in the upper shader to tune its color. Each camera stores its light vector and resolution. The script restores these settings for each named station. Raking light has +1.1 EV for both gap tests.

## Edit the weather

In [weather.h](weather.h) adjust the two banks and the individual plume endpoints, endpoint slopes, widths and opacity. The guide coordinates are measured in pixels in the K1 framing, east right and south down. The center is (612, 626), radius 591.724, observer at 4.3 radii. The program projects **directions** onto this plane only to query curves. It reads no image. Change the seed for another realization of the billows with the same guides.

[weather.cpp](weather.cpp) evaluates both decks at the same planetocentric directions. Local +Z is north, +X is zero longitude and +Y is 90° east. Texel centres run west to east and north to south. Smooth value noise advects progressively finer structure in Cartesian coordinates. Latitude stretching turns high-frequency variations into zonal wisps. On the reverse side a bent ochre front splits the pale cloud, with less contrast near the poles.

- The north bank overlaps rounded billows. The southern bank shears along a rising diagonal. Each plume has a wide, partly transparent envelope and several much finer strands. Longer plumes have room to split. The opacity falls before the tip reaches the northern bank.
- A separate lower wave field runs across the plumes, with roughly 0.036 radians (700 km) between rows near the equator. The appearance represents a single rotating weather pattern. There is no fluid simulation.
- Each raw sample is six unsigned bytes. RGB is unlit sRGB lower color. The next three channels are linear upper coverage, brightness and warmth. No illumination enters the maps. The Blender materials mix diffuse and transparent scattering on two concentric spheres. Real shadow rays make the offset change with lighting.
- The regional pass repeats the same function on 6° W to 26° E and 8° S to 8° N. Centered atlas coordinates fade with smoothstep from 0.39 to 0.49 of the full span along either axis. The edge stays entirely global. Blender samples two full regional fields. The browser’s smaller, linear RGB survey carries coverage, brightness and the lower pigment fraction. It inherits the slower warmth variation from the globe. The renderer samples the same blend on the eye, lower and light paths.
- [pack.py](pack.py) filters color in linear light and data by area. [verify.py](verify.py) checks hashes, registration, decoded renders, filter results, the gap, pole spread, wrap and all four blend strips. Keep comparison candidates outside the checkout.

## Review the production path

```sh
corepack pnpm install --frozen-lockfile
corepack pnpm exec playwright install chromium
corepack pnpm run build
corepack pnpm preview --host 127.0.0.1 --port 5487 --strictPort
```

In another shell with the same variables, run the following commands.

```sh
base=http://127.0.0.1:5487
node scripts/check-hosted-routes.mjs "$base"
node "$t/capture.mjs" "$base" "$work/viewer"
node "$t/plates.mjs" "$a" "$work/viewer" "$work/plates"
```

Inspect the PNGs and the resource timings in `captures.json`. The harness starts with ordinary URLs. It aborts or delays one request only in the last four isolated contexts. Use the optional third argument `short` to compare map sizes in an otherwise identical build. For the larger trial copy the two 4096 outputs into a scratch checkout’s planet directory, substitute 4096 for 2048 in CloudVeil.ts and run Vite build and preview there. Vite makes both startup mips. Leave the survey unchanged.

Run `corepack pnpm assets:credits` after registering any changed images, then `assets:check`, `lint`, `typecheck`, `test`, `build`, `e2e` and `format:check` with the same package manager. The committed Playwright screenshot baselines are for Linux.
