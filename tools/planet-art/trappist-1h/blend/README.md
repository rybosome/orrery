# The Missing Rim in Blender

Follow the [map instructions](../README.md#rebuild-the-maps) first. Use the resulting `tool`, `work`, `PYTHON` and `RELEASE` variables from the repository root. Set `BLENDER` to the executable path if Blender 5.3.1 is not on your PATH. For a quick check, render just three views.

```sh
pnpm install --frozen-lockfile
export BLENDER="${BLENDER:-blender}" DEVICE=CPU THREADS=6
bash "$tool/blend/render.sh" "$RELEASE" "$work/quick" 768 5 matched,window,far --dice 1.85
```

The [complete run](#reproduce) saves `TRAPPIST-1h.blend` in the Cycles output directory. Open this file in Blender. The blue-gray marks inside the western hollows belong to the surface. Moving the Sun changes shadow and brightness without moving any deposit.

Press F12 for Cycles. The solid viewport uses unlit global color to make the globe easy to navigate. The displaced terrain, higher resolution inset and light response appear at render time. The packed project carries all eight textures, 28 cameras, a Sun, editable controls and a copy of the assembly scripts. No embedded Python runs on open.

## Navigate

The two scenes share the terrain and rig. Use **1x1 / Globe** for square views and **3x2 / Hollows** for wide views. Each timeline marker selects a camera and keys the Sun. The two scenes open on frames 1 and 25 respectively. See the Text Editor’s **00 / The Missing Rim** and [camera metadata](views.json) for the complete list.

| Frames | Scene   | What to inspect                                                                 |
| ------ | ------- | ------------------------------------------------------------------------------- |
| 1      | Globe   | M1d framing with the old floor, eastern bite, pair of outcrops and three glints |
| 2–6    | Globe   | Full, quarter, grazing, reverse and a relit far side                            |
| 7–10   | Globe   | North, south, 180° seam and distant disk                                        |
| 11–13  | Globe   | Day, east and west with the opening light held fixed                            |
| 14     | Hollows | Closer inspection of the longitude wrap                                         |
| 15–17  | Globe   | Whole regional chart with the opening, opposing and overhead lights             |
| 18     | Globe   | Three hollows at the western edge of the plain                                  |
| 19–20  | Hollows | Middle glint from directly above, then a closer look at the lower shelves       |
| 21–22  | Hollows | Upper and lower hollows on the global map                                       |
| 23–24  | Hollows | Eastern impact and two northern remnants                                        |
| 25–28  | Hollows | R2 window, overhead light, reversed light and lower light                       |

Frame 1 looks at 52.32373589° W, 0° latitude, from 4.3 radii. A 29.444768° square field gives a 91% disk. The white-balanced Sun spans 1.026524°, centered at 0.32373589° W, for a 52° phase and illumination from screen right. Move and key the Sun’s position around the origin to test other angles. The projection, light and longitudes use the Orrery comparison convention. Diagnostic lighting is independent of the adopted spin model.

**Window** uses a shifted film gate, retaining the exact rays through M1d’s 114 × 76 pixel window at (211, 587). The fitted disk is 1,140.778 pixels across, centered at (627.394, 628.197) in image coordinates measured from the top left. Focal length in those units is half the fitted diameter times √(4.3² − 1). Both camera shifts use the smaller frame’s width, positive to the right and upward. This preserves direction and perspective. R2 was independently illustrated, and displaced relief causes real parallax. The overhead **region** and **approach** cameras instead span 1,040 and 380 km on the local tangent plane.

## Edit

Turn on the eye for **Basin geography** in the Outliner. Select a curve and move knots in Edit Mode. A Geometry Nodes modifier projects guide lines onto a sphere slightly above the surface. Use the display modifier’s optional half-widths on long paths. Single-point curves mark crater centers and display the nominal crater radius. Guide widths reflect the previous bake. Change **width_km** and **strength** in Custom Properties for the next bake. The names, control order and closed status must remain consistent with [controls.py](../controls.py). Craters need exactly one knot. The rendered maps change after an external rebuild.

Save an edited copy as `edited.blend` in the work directory, then export the guide points. The exporter refuses to overwrite existing files.

```sh
mkdir -p "$work/edit-home"
HOME="$work/edit-home" "$BLENDER" -b --factory-startup --disable-autoexec "$work/edited.blend" \
  --python-exit-code 1 -P "$tool/blend/guides.py" -- --export "$work/edited.json"
"$PYTHON" -B "$tool/rebuild.py" "$work/edited" --controls "$work/edited.json" --threads 6
bash "$tool/blend/portfolio.sh" "$work/edited" "$work/edited-cycles"
```

The globe's custom **height_gain** changes both displacement and tangent slopes without rebaking. The two contrast inputs in **02 / East, north, out** separately adjust the shading detail on the globe and inset. To inspect true scale, use height_gain 1, both contrasts 1 and the grain input 0. Select the **Clay and true relief** material for untextured, displaced geometry or **Unlit albedo** for the color alone. The clay and unlit materials are retained as alternate data blocks in the packed file.

## Geometry and material

The 4,817 km datum uses +Z north, +X at zero longitude and +Y at 90° east. A welded shell of 24,576 quads uses camera-adaptive Catmull–Clark subdivision with a radial correction to restore the sphere before adding height. Physical displacement stays at 1×. The 16-bit height channel decodes as 16,384 × (code / 65,535 − 0.5) meters. Normals encode east, north and outward components with 4× physical gradients. The shader removes that encoding gain, then applies 3.2× shading contrast on the globe and 1.4× on the finer inset. This exaggerates small slopes for legibility without enlarging silhouettes or cast-shadow geometry. A procedural grain fades from close range to zero by 1,450 km camera distance.

The global textures are 8,192 × 4,096. Normalized direction gives longitude and latitude, independent of mesh face boundaries. The UV guard prevents cubic height sampling across opposite poles. The 4,096² gnomonic inset is 1,500 km wide on the tangent plane at 83.6° W, 0.3° N. All four channels and their shading contrast use a fifth-order blend across the band where the larger absolute chart coordinate reaches 38.5% to 49.5% of total width. The separate northern and southern terrain surveys support horizon tests outside this Blender assembly.

A white Sun illuminates rough dielectric rock and frost. The projected-disk response mixes 77% Lommel–Seeliger and 23% Lambert with a grazing limit. The Principled dielectric index varies from 1.48 for rock to 1.31 for bright grains, and specular level is 0.10. The **Particulate response** group approximates light returned from nearby slopes through the emission input of the shader. This is an artistic visibility adjustment. It follows the stellar direction, falls to zero beyond the horizon of the finite disk and adds no permanent illumination to a map. The coefficient starts at 0.205 of a 0.9 budget. Low incidence increases it most over bright grains and lifts the deepest dark shelves. Set **Scattered return** to zero to isolate direct illumination. There is no atmospheric layer or ambient world illumination.

**Native** renders keep the same lights and textures while returning tangent contrast to 1× and disabling procedural grain. **Direct** renders keep the selected tangent treatment and the same direct Sun strength, π × 0.7155, while removing the simulated return. Both diagnostics use the same cameras, sample counts and image sizes as their counterparts. These tests separate visibility, surface relief and plausible cold-trapping conditions. Use the terrain horizon analysis to assess shelter.

## Reproduce

With the variables from the quick check, build the full project, reopen it in a fresh process and reproduce the lighting comparisons. Keep the source files unchanged between assembly and audit because the audit compares the embedded scripts with their files on disk.

```sh
frames="$work/cycles"
bash "$tool/blend/portfolio.sh" "$RELEASE" "$frames"
"$PYTHON" -B "$tool/blend/measure.py" docs/planet-art/trappist-1h/approved "$frames" > "$frames/tone.json"
"$PYTHON" -B "$tool/blend/illumination.py" "$frames" > "$frames/illumination.json"
node "$tool/blend/evidence.mjs" "$frames" > "$frames/evidence.json"
```

Repeat just the audit with `bash "$tool/blend/reopen.sh" "$frames" "$work/reopened"`. All Blender calls use isolated background processes.

The production run uses CPU Cycles with six threads, Standard display transform, fixed seed, 16 samples for the two primary 16-bit images and no denoising. The square is 1,440 × 1,440 and the window is 1,023 × 682. Keep the offscreen dicing multiplier at 56 for the very narrow window. Increasing that camera’s resolution or refining offscreen polygons sharply raises memory use. See the generated `renders.json` for individual settings.

[Reopen](reopen.py) checks the linked scenes, all camera stations, Sun, angle and gain drivers, packed image bytes, color spaces, source copies and editable control round-trip. It verifies projected guide geometry and 25 window rays before rendering both opening frames. [Compare](compare.mjs) reads every RGB sample at the original bit depth. Image metadata can change between processes. Tone measurements use 8-bit display codes only to compare broad M1d and R2 landmarks against the original production renders.

## Results on the reference build

The fresh-process audit recovered all eight source images and checked 121 editable guides. The largest projection discrepancy across 25 R2 test rays was 0.00039 M1d pixel. The globe and R2 frame matched every RGB sample after reopening. PNG payload checks found identical compressed pixel streams. The full file hashes differ because Blender records render times and dates. The wide render also records the linked scene name when reopened.

The light test selects bright, cool interiors from the overhead-light frame, excludes the edges and follows 1,440 fixed image positions. Their median encoded luma was 183 under overhead light, 77 in the opening view, 61 with lower light and 93 with reversed light. In the direct-only opening view every channel at those positions was zero, even at 16-bit precision. Their visibility in the production frame comes from the modeled indirect return. This tests a subset of visible interiors. It cannot establish what would remain frozen on the real planet.

The floor and east plain came within one display level of the M1d median. The southern sweep is about eight levels brighter. The east reads more softly than in the illustration. R2's long eastern edge and isolated pockets survive, but there is less visible detail in the shadowed shelves and the head is narrower. The upper and lower close views enlarge global samples roughly 3.7 km apart. Their softer detail limits close inspection. The central survey samples every 366 m at its center.
