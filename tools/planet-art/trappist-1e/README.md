# TRAPPIST-1 e · The Breakwater

[Approved studies and physical assumptions](../../../docs/planet-art/trappist-1e/README.md) · [Scene](../../../src/scenes/trappist1.ts) · [Cloud and ocean shader](../../../src/scene/wet.glsl)

Start at the long ice point in [W9](../../../docs/planet-art/trappist-1e/approved/W9.png). Follow the channel into [the skerries](../../../docs/planet-art/trappist-1e/approved/S2.png) and look for three floes on the lee side. The line of shields, ice flow, broken shore and directed outflow all have spherical controls. The illustrations inform their placement. No generator reads the reference pixels. The ocean, climate and geography are speculative.

## Bake and verify

Run from the repo root. Use a fresh **absolute path outside the checkout** for each build. A bake needs about 8 GB plus space for scratch files. The reference platform was Apple silicon, Apple Clang 17 with C++17, CPython 3.12.12 and the [pinned libraries](requirements.txt). The raw fields use little-endian float32. Work in the normal Python interpreter with assertions enabled.

```sh
tool=tools/planet-art/trappist-1e
out="$HOME/OrreryArt/e-breakwater"
venv="$HOME/.venvs/orrery-e"
python3.12 -m venv "$venv"
export PYTHON="$venv/bin/python"
"$PYTHON" -m pip install -r "$tool/requirements.txt"
"$PYTHON" -B "$tool/test_pipeline.py"
"$PYTHON" -B "$tool/playback.py"
THREADS=5 bash "$tool/rebuild.sh" "$out"
"$PYTHON" -B "$tool/verify.py" "$out"
```

[Fast tests](test_pipeline.py) exercise the controls, camera registration, output isolation and release selection without a large bake. [Playback](playback.py) samples the actual SPK and pole and spin model. The reference star is 0.483092° east of +X and 2.15912° across at the initial time. The 52° phase camera is 4.3 radii from center at 51.516908°W, north up. Keep the climate in the synchronous frame. Move the observer to change phase.

[The build](rebuild.sh) stages the numerical source, compiles the terrain and weather generators with floating-point contraction disabled, bakes all fields, filters the working set for Blender and writes four candidate resolutions plus the mixed export. The following reports are generated automatically.

| Report in `review/`              | Check                                                                                                                                                  |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| [terrain.json](audit.py)         | Surface vs bed, liquid classification, water normals, signed displacement encoding, area fraction, wrap, pole rings and chart edges                    |
| [weather.json](weather/audit.py) | Cloud coordinates and physical heights, normal lengths, [exact seam and pole directions](weather/probe.cpp), overlap and opacity at selected landmarks |
| [opacity.json](encoding.py)      | Exact coverage in both global and regional exports after resampling, plus quantization in occupied cells                                               |

[verify.py](verify.py) compares the mixed export to the fourteen shipped files. To compare all 216 asset files, including decoded samples and binary fields, bake a second copy and run [check_rebuild.py](check_rebuild.py). Encoder versions, compilers and CPU math libraries can affect byte equality.

```sh
second="$HOME/OrreryArt/e-second"
THREADS=5 bash "$tool/rebuild.sh" "$second"
"$PYTHON" -B "$tool/check_rebuild.py" "$out" "$second" > "$out/review/regeneration.json"
```

## Render, relight and edit

The full portfolio uses Blender 5.3.1 with Cycles, Node 22 and the locked pngjs package. Use `BLENDER` to specify a different executable path and `DEVICE=CPU` on systems without Metal. Each build and verification runs in a fresh background process with a private home directory.

```sh
pnpm install --frozen-lockfile
export BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"
export BLEND_HOME="$out/blender-home"
DEVICE=METAL THREADS=8 bash "$tool/render.sh" "$out/scene-inputs" "$out/frames"
```

[render.sh](render.sh) fixes the views, gain, dicing and sampling choices. For a short CPU check instead of the portfolio, use the following.

```sh
PACK=1 bash "$tool/blend/build.sh" "$out/scene-inputs" "$out/quick" 480 3 matched,strait,approach,pinch
bash "$tool/blend/reopen.sh" "$out/quick" "$out/quick-check"
```

Open `frames/blender/TRAPPIST-1e.blend`. The [assembly](blend/assemble.py) packs 38 images and 82 editable guides. Frame 1 gives the benchmark view. The 35 camera markers are separate stations in a fixed weather snapshot. For regional views marked 1.5 in `cameras.json`, set the image height to two thirds of its width. Enable the eye icons on the three sky objects for interactive weather previews. Render with Cycles to see true displacement. Key a new position on the Sun object to relight all layers. The full build includes the 185 km approach, alternate sun directions, individual layer tests and controls at physical relief. [Reopening](blend/reopen.py) verifies packed images, cameras, illumination, dependencies and export of the original guides, then [compares](blend/compare.cjs) the rerendered first frame using the stored channel depth.

To change the coast in Blender, expose the hidden **Shore and relief** collection. Move knots around the center in Edit Mode. The spherical guide modifier updates their displayed position. Change strength and width on the corresponding objects and save an edited copy. Export to a new file and bake again. Preserve the guide identities and ordering. Large changes may need matching updates to the [weather paths](weather/guides.hpp), [chart centers](sites.txt) and cameras.

```sh
"$BLENDER" -b --factory-startup --disable-autoexec "$out/edited.blend" \
  --python-exit-code 1 -P "$tool/blend/guides.py" -- --export "$out/revision.json"
bash "$tool/rebuild.sh" "$HOME/OrreryArt/e-revision" "$out/revision.json"
```

## Ground and sky

[controls.py](controls.py) transforms hand-placed landmarks through perspective rays and nested study coordinates to body-frame longitude and latitude. [terrain.cpp](terrain.cpp) evaluates coast distances, volcanic shields, erosion, bed elevations, ice transport and fractures on the sphere. [bake.py](bake.py) writes unlit sRGB albedo, linear masks, roughness, tangent normals and displacement. There is no baked illumination, shadow, atmosphere or glint. The computed open sea covers 28.19% of the sphere by area.

| Master  | Samples        | Equator or chart center pitch | Full span and center          |
| ------- | -------------- | ----------------------------- | ----------------------------- |
| maps    | 16,384 × 8,192 | 2.250 km                      | Global, 180°W to 180°E        |
| strait  | 4,096²         | 745 m                         | 3,050 km at 44.85°W, 8.70°S   |
| south   | 4,096²         | 557 m                         | 2,280 km at 64.90°W, 37.50°S  |
| summits | 4,096²         | 310 m                         | 1,270 km at 42.66°W, 12.54°S  |
| pinch   | 4,096²         | 135 m                         | 555 km at 48.5591°W, 6.2225°S |

The radius is 5,868 km. North is +Z and east runs toward +Y. The atlas has no longitude offset. Local charts sample the direction of `5868 × up + x × east + y × north` with x and y in km. Their fifth-order fade runs from 0.385 to 0.495 of the full width on each side. The terrain header stores `tile_east = longitude + 90°` for compatibility. All other geographic inputs use physical east longitude. Inspect all four edges under grazing light in addition to the numerical checks.

The float TIFFs carry bed and visible elevation in km. Decode 16-bit displacement as `40 × code / 65535 − 20` km. Water lies at zero in the physical data. The nearest integer code places it about 0.305 m high. Tangent normals use east, north and outward. Decode `2 × RGB − 1`, divide the tangent components by four and normalize for unit physical slopes. Cycles exaggerates exposed land heights by 1.72× and island slopes by 3.15×. The `physical/` comparison sets both to one.

[sky.cpp](weather/sky.cpp) samples low streets, convective towers and sheared outflow. [pack.py](weather/pack.py) writes linear RGB maps at 8,192 × 4,096 globally and 4,096² over the strait. Red is normal-path opacity, green is top altitude within the 0.5–4 km or 5–15 km range and blue determines scattering color. Interpret height and color only where cloud is present. Separate normals emphasize relief. The two surfaces approximate cloud thickness, most visibly at grazing incidence.

[scene_inputs.py](scene_inputs.py) reduces the global ground to 8K, the strait and its cloud fields to 3,072² and the southern survey to 2,048². The pinch and summit surveys retain their full resolution. [runtime.py](runtime.py) resamples across the antimeridian, renormalizes tangent maps and encodes 4:4:4 JPEG for albedo and normals, linear PNG for coverage and optical data. In the cloud PNGs green and blue are cleared where red is zero. The all-pixel mean errors in `material.json` include those empty cells. Use the opacity report for errors over occupied cloud.

[The mixed set](mixed.py) retains the 4K global fields except 2K roughness and low-cloud normals. Six 2K square channels refine the strait. Additional geometry and the two innermost surveys stay in Cycles. Use the [viewer guide](viewer/README.md) and [full scene checks](viewer/scene.mjs) to inspect loading, the restored camera and cloud response.
