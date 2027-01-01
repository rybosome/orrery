# Making a planetary surface for Orrery

[Venus · Into evening](venus/README.md) · [Neptune · the southern streamer](neptune/README.md) · [Uranus in northern spring](uranus/README.md) · [Following Epsilon](uranus/rings/README.md) · [Saturn · Honey and pearl](saturn/README.md) · [Jupiter · a wake in motion](jupiter/README.md) · [Three Kepler-47 briefs](kepler-47.md) · [The Window](kepler-47b/README.md) · [The Bend](kepler-47d/README.md) · [The Broken Collar](kepler-47c/README.md) · [Seven TRAPPIST-1 briefs](trappist-1.md) · [How b was made](trappist-1b/README.md) · [How c was made](trappist-1c/README.md) · [How d was made](trappist-1d/README.md) · [How e was made](trappist-1e/README.md) · [How f was made](trappist-1f/README.md) · [How g was made](trappist-1g/README.md) · [How h was made](trappist-1h/README.md) · [Live material preview](../planet-preview.md)

![The approved concept for b, the displaced Cycles globe and an Orrery material preview with the 4K export](trappist-1b/benchmark.jpg)

The first question for a new body is what someone should recognize when the disk is only 150 pixels across. The second is what they should discover when they get close. For TRAPPIST-1 b the answers were a broken copper ring and evidence of successive floods. On c, pale rock passes through a gap in a dark ridge. Up close, a younger impact cuts the ridge where it overtook an older crater wall.

![The original mixed concept for c, Cycles render and Orrery material preview with the 4K export](trappist-1c/benchmark.jpg)

On d the dark plain changes direction around a small piece of brighter crust. The first discovery on approach is the old crater open to the plain. Farther north the bronze flecks become visible.

![The Cleft in the approved C4b illustration and a matched Cycles render](trappist-1d/benchmark.jpg)

On e the dark water between the ice and the clouds stays visible down to a thumbnail. As you approach, a single white point splits into two shores. A channel threads between them past the rocks that hold the ice in place.

![The Breakwater in the approved W9 illustration and a matched Cycles render](trappist-1e/benchmark.jpg)

On f, follow the dark band up the step. A single pale crescent separates into two broad plates and hundreds of smaller fragments. A thin crack crosses the smaller plate and runs on through the dark ice.

![The Offset in the approved O2c illustration, a matched Cycles render and the Orrery material preview](trappist-1f/benchmark.jpg)

On g, the hooked middle spur divides two glaciers. Follow the pale strip around its tip. The glaciers run side by side until the last ridge sinks beneath a short fan of blue ice.

![The Comb in the approved C3b illustration, a matched Cycles render and the Orrery material preview](trappist-1g/benchmark.jpg)

On h, two short ridges and a faint southern arc mark the edge of an ancient basin. The missing part of the circle tells us where a younger impact struck. Zoom in on the silver flecks to the west to see where bare rock divides the frost.

![The Missing Rim in the approved M1d illustration, a matched Cycles render and the Orrery material preview](trappist-1h/benchmark.jpg)

## 1. Gather evidence and agree on a benchmark

- Read the relevant scene and [body-frame conventions](../scene-authoring.md). Record radius, spin, the direction toward the star, lighting, viewing distances and available material channels. Separate observations, model assumptions and inventions. Check recent primary research for the specific planet before treating an earlier brief as current science.
- Look at actual orbital imagery. Pick at least one whole disk and one regional analogue at a known ground scale. Record which relationship each image illustrates, where it came from and what use is permitted. A severely oblique photograph can exaggerate the apparent height of a flow front.
- Ask for plain-language preferences with pictures. Useful questions include what should stand out at a distance, how different old and young terrain should look and how much of the older surface should survive. Offer a small set of genuinely different compositions. Hold disk size, phase, light direction, exposure and background steady. Show both full-size images and thumbnails.
- Refine the preferred option by changing one important relationship at a time. A regional study can describe how the landforms touch. Treat independently generated views as illustrative unless their geography is registered.
- When a design decision is pending, get approval for a specific image and a short written description before production. Record the choice, alternatives, landmark positions, palette, things to avoid and the limits of the evidence. Reuse an existing approval when it applies. Keep the approved images unchanged throughout review.

## 2. Design processes at several scales

Write a relative history first. For each event identify what it buries, cuts through, exposes or leaves alone. Draw major provinces in spherical coordinates. Design a different composition for the far side. Reserve quiet areas where the eye can read a large structure.

| Scale      | Decision                                                                      | Test                                                    |
| ---------- | ----------------------------------------------------------------------------- | ------------------------------------------------------- |
| Whole body | Light and dark area balance, hemispheric asymmetry and one memorable landmark | Shrink the disk and rotate it.                          |
| Province   | Basins, shields, uplands, ice fields or drainage divides                      | Trace each boundary across the unlit map.               |
| Region     | Interlocking sheets, breached rims, ejecta fans, fracture belts               | Follow one old feature through a younger deposit.       |
| Local      | Broken terraces, lobate toes, slump scars and isolated remnants               | Reverse the sun and check the relief.                   |
| Material   | Fresh rock, weathering, grain, ice and reflectance                            | Compare color, clay and roughness under several angles. |

A frequent failure is a convincing silhouette covered in fine grain with nothing meaningful between the two. Give each region its own age, process and neighboring constraints. Vary the widths and continuity of its margins. For an ice world, a ridge that deflects one glacier and disappears under the next can do the work of b’s buried rim.

Estimate visible ground scale before adding detail. For a diameter `D` and an image disk `N` pixels across, `D / N` is a rough average km per pixel. A global map of width `W` samples `πD / W` km at the equator. A front visible on an entire Earth-sized globe may stand for a volcanic province made of many eruptions. Spend extra resolution where a closer camera can resolve it.

## 3. Build a relightable surface

1. Keep authoring files in a dedicated directory outside the checkout. Give each iteration its own source snapshot, seeds, camera and material settings, outputs and brief critique. Retain the best prior version.
2. Author important shapes deliberately with editable paths, geometry or localized masks. Evaluate relief on the sphere. Apply events in order, comparing elevations when appropriate. A flooded crater should have a floor continuous with the adjoining plain through its gap.
3. Derive unlit color, displacement, normals, roughness and diagnostic masks from shared fields. Erosion, deposits and exposed slopes can change rock color. Cast shadows, specular highlights and the light direction belong to the renderer. Never wrap a lit concept around the globe.
4. In Blender, keep a fast control mesh and evaluate displacement at render time. Use the real radius to define heights and gradient distances. Document any display exaggeration separately. If a close-up needs another survey, sample the same terrain at higher density, transform slopes to the same tangent basis and feather the boundary.
5. Bake north-up 2:1 maps. Use sRGB for albedo, linear data for OpenGL tangent normals and roughness, and a white texture tint for neutral inspection. If a warm scene changes the palette, compare a scene-specific tint against white at the same phase. Record both settings. Preserve high-precision heights and masks separately. Correct for longitude convergence in the gradients. Renormalize downsampled normals and measure errors after compression.

The [b pipeline](../../tools/planet-art/trappist-1b/README.md) and [c pipeline](../../tools/planet-art/trappist-1c/README.md) share camera, capture, packing and comparison techniques. Replace the geology, controls, survey locations, dimensions, material response and review captions to suit the new body.

For a wet world, trace both paths of the light. The star must illuminate liquid water and the reflection must reach the camera. In [e’s pipeline](../../tools/planet-art/trappist-1e/README.md) each path crosses two cloud layers. Move the camera until the reflection passes under a cloud and then across a coastline. Check the incident shadow first, then the cloud in front of the camera. Use a separate liquid mask so blue ice stays out of the reflection.

For a close approach, divide the width of ground in frame by the survey spacing. On c the 175 km view had only 551 samples across a render 2,160 pixels wide. A smaller survey nested in the first raised that to about 2,390 samples. [Compare elevations across the overlap](../../tools/planet-art/trappist-1c/registration.py) by projecting the same points into both grids. Then inspect the join in a wider shot with light from both sides. On d, [test each edge against its immediate parent](../../tools/planet-art/trappist-1d/joins.py) and [render the transitions](../../tools/planet-art/trappist-1d/edgeviews.py) with the same stellar direction. Check both the alignment and the change in sharpness across the blend.

## 4. Inspect every meaningful revision

Render the current surface in Blender. Inspect the actual pixels, including close crops. Export the matching maps and load them in the [Orrery preview](../planet-preview.md). Capture the same camera again. Use Blender Python through MCP and viewport screenshots when available, and check the live scene through computer use. Background Cycles renders and saved PNGs make repeatable comparisons possible.

For quick checks during a bake, use **Freeze reference** in the preview. For a persistent review, save the images before changing the inputs. From the repo root, this command expects an external directory containing `albedo.jpg`, `normal.jpg` and `roughness.png`. Substitute the current build and material settings.

```sh
build="$HOME/OrreryArt/b-maps"
maps="$build/web/4k"
pnpm planet:preview --albedo "$maps/albedo.jpg" --normal "$maps/normal.jpg" \
  --roughness-map "$maps/roughness.png" --normal-scale 1.7 --roughness 1 \
  --phase 53 --capture "$build/quick-review"
```

The [extended capture script](../../tools/planet-art/trappist-1b/preview.mjs) drives the same preview camera, including arbitrary longitudes, latitudes, distances and phases. Run it with `--help`. The [c version](../../tools/planet-art/trappist-1c/preview.mjs) also tests TRAPPIST-1 lighting and filtering with `--warm` and runs Orrery’s initial mip generator with `--startup`. Match the first frame and fully loaded view at both focus and distant scales. A texture that displays in a direct preview can still exceed the build decoder’s memory limit. Check the actual destination scene for alignment, postprocessing and the transition as the maps load.

| Required view                                                | What can go wrong                                                                                           |
| ------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------- |
| Matched concept, full lighting and unlit albedo              | Framing disguises poor composition, one exposure conceals weak color separation or highlights are baked in. |
| Quarter phase, grazing and reversed light                    | Flat margins, implausible cliffs, inverted normals, repeated crater profiles or highlights that stay fixed. |
| Far side and both intermediate longitudes                    | Duplicate landmarks, abrupt changes of scale or a visible longitude seam.                                   |
| Both poles and a close pass across 180°                      | Pinching, opposite-pole bleed, radial blur or a hard discontinuity.                                         |
| Close-up and low oblique pass                                | Soft regional detail, tiled grain, steps at inset boundaries or conflicting geological ages.                |
| Untextured clay                                              | A painted feature has no corresponding shape or shadow.                                                     |
| Distant disk, compressed maps in Three.js and the real scene | The landmark vanishes, the wrong hemisphere faces the camera or a fallback color replaces a failed load.    |
| Clear sky, separate cloud layers and moving reflection       | The shore moves with the clouds, the reflection shines through them or sea ice lights up like open water.   |

Build a comparison sheet with the approved image, previous best, candidate and relevant photographic reference. Match disk diameter, camera and phase for like-for-like views. Keep exposure fixed for that comparison. Record any crop, projection or lighting mismatch that prevents a direct comparison.

Write down the strongest discrepancy, its likely cause, the change and what would count as improvement. For example, a blurry pole in WebGL with sharp craters in Blender calls for a sampler and mesh test using identical maps. A weak wall in both clay and color calls for changing the bed and flooding levels. Revisit the same evidence after the change. Revert regressions. Replace the modeling approach if it keeps producing the same failure.

## 5. Finish and hand off

Continue independently once the direction is approved. Stop when the main landmark, age relationships, material response and smaller structures survive the full review set, and another targeted pass no longer makes a meaningful improvement. State any unresolved gap and the most promising remedy.

- Reopen the packed scene in a fresh Blender process and render a known station. Check the dependencies and compare decoded pixels. Verify output dimensions, signed height encoding, normal directions, seam statistics and runtime sizes. Rebuild the maps from the saved source in a fresh folder and [compare hashes and decoded pixels](../../tools/planet-art/trappist-1d/reproduce.py). Numerical checks complement the picture review.
- Preserve a concise explanation of the history, sources, rights, editing instructions and rebuild command. Present the concept beside the final render, alternate hemispheres, a close-up and the actual web result. Report the size and limitations of the web export.
- Keep source tools, small approved references and provenance discoverable here. Keep master maps, Blender projects and intermediate renders in the external workspace. For approved integration, follow [scene authoring and release checks](../scene-authoring.md), including a deployed asset check and a restored share link.
