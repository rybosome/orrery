# Last light · TRAPPIST-1 h · local study 1

[Approved L3](../../../../docs/planet-art/trappist-1h/approved/L3.png) · [Regional study](../../../../docs/planet-art/trappist-1h/approved/R2.png) · [Rebuild](#rebuild)

Follow the bare stone down from the right until its tip divides the pewter-colored ground. The closer ridge cuts across the short arm. Look for the little pits on both sides of the divide, then compare the fork under a higher light.

This is a separate interpretation of the approved oblique illustration within [R2](../../../../docs/planet-art/trappist-1h/approved/R2.png), centered nominally at 84.73° W, 0.73° S. Its 85 km field spans only about 12 equatorial samples in a 4,096-wide map. The layout, photometry, relief and shelter are specific to this study. The global terrain has its own geometry and checks. No mesh from Last light loads into Orrery. The reference pictures supply no pixels to the render.

## Open in Blender 5.3.1

Open the generated `Last-light.blend`. The saved scene includes both meshes, vertex data, shaders, three cameras, a keyed Sun and the four principal source files as text. Use the frame markers. Cameras change automatically. No external scripts, material files or plug-ins are needed to view the scene. For frames 4 and 5, set the material override in View Layer Properties as shown. Restore an empty override for the other frames. The batch renderer does this automatically.

| Frame | View     | What to look for                                                                                                   |
| ----- | -------- | ------------------------------------------------------------------------------------------------------------------ |
| 1     | Grazing  | 5.60° above the datum. A sliver of starlight picks out the upper edge of the spur.                                 |
| 2     | Reverse  | Azimuth rotated 180°. Watch the distant wall and the separate pocket entering at left. The fork remains in shadow. |
| 3     | Higher   | 15° above the datum. The moving shadow edge crosses the upper arm.                                                 |
| 4     | Albedo   | Choose **Substrate · unlit**. The chipped margins and disturbances inside the silver stay visible without shading. |
| 5     | Clay     | Choose **Relief · diffuse clay**. Read the two hollows without color differences or shader normals.                |
| 6     | Overhead | The lower arm reaches past the lip that hid part of it in frame 1.                                                 |
| 7     | Closer   | A 33 km field from 28° above horizontal. Check the pits and the undercut appearance of the tip.                    |

All masters are 16-bit RGB. Compact display copies round to eight bits without resizing or changing exposure. The main camera is orthographic, 29° above horizontal. One Blender unit is 1 km. +X is screen right, +Y runs away from the observer. Local east points 62° counterclockwise from +X in this adopted composition. The stellar diameter is 1.026524°. The Sun is distant and parallel across the patch. Blender's Standard display transform, a warm direct source and a broad, directional world fill approximate the appearance of lit rock and indirect light. The fill is an artistic light source held fixed during the tests. It does not imply a visible atmosphere. Diagnostic light changes are hypothetical.

## Shape, edit and resample

1. In [cut.cpp](cut.cpp), edit the station chains for the large eastern wall, its second ledge, the shoulder tapering into the spur, two distant ridges and two slumps near the observer. Station values use a 1,536 × 1,024 oblique sketch of the undeformed datum. Curves are hand-authored. Heights, widths, exposure and slopes are set separately in kilometres. Profile blends and distorted joint fields introduce broken crest lines. A tangent-plane sag term uses h's 4,817 km radius.
2. The older wall precedes the slumped shelves and fork. The model leaves room for a separate smaller hollow at left. An inventory in the floor of these hollows supplies candidates for frost. Pits of varied preservation interrupt that inventory and cut the relief. Younger pitting and older, subdued forms share the same seeded generator. The **Frost** point attribute is the remaining fractional cover after testing depositional height, slope, disturbance and shelter. The **Lithology** point color mixes the exposed rock and frost in linear light before any camera or lighting is introduced.
3. [light.py](light.py) builds an editable 1,861 × 1,616 quad grid at roughly 57 × 93 m spacing, with 3,007,376 vertices on a 106 × 150 km support. The terrain includes off-camera relief for casting shadows. The tallest model vertex reaches 13.39 km above the tangent datum on the broad far scarp. The hero view deliberately exaggerates relief, especially that high back wall. Loose stone is a second mesh of 43,571 angular pieces. At this scale the larger pieces stand for crag groups. Their bases intersect the ground. Two procedural bump scales add roughness below the mesh resolution. The open edges are intended for these seven cameras.
4. Edit the source to regenerate a new version or sculpt a copy of the saved mesh. Changing relief manually does not recalculate the frost automatically. The renderer reads **Lithology**, so hand-paint changes there when inspecting the effect of new coverage.

## What lies in shadow

The [local model](cut.cpp) starts with 611.7 km² of candidate cover and retains 599.7 km², weighted by fractional cover in plan. That includes the left-hand basin and terrain outside the camera window. These are design choices. The study checks the direct beam only. The availability and chemistry of volatiles, heating from neighboring slopes, the atmosphere, subsurface heat transport and thermal survival are open.

- The adopted stellar path and angular size in the [art direction](../../../../docs/planet-art/trappist-1h/README.md) motivate a conservative 6.70° upper angle in the tangent frame. For each candidate vertex, the generator looks east for a single grid column where the complete azimuth interval of ±0.56° is screened, including each linearly interpolated segment between the bounding rows. It tests the longest horizontal run within the interval at that column and adds a 2 m height margin. This deliberately rejects a candidate if shelter would require several disjoint obstacles. Smooth mask interpolation between vertices and finite-star penumbrae remain approximations.
- The reopened mesh checks cast independent rays from 20 cm over 26,608 vertices with coverage above 20%. The main bed blocks the opening light and the three upper rays at −0.56°, 0°, +0.56° in **all 26,608 cases**. These tests omit loose fragments. With the star lifted to 15°, 23,061 sites receive direct center rays. Reversing the grazing source lights 7,752 sites in the peripheral hollow. All 15,674 sampled sites around the fork remain shielded under reversal.
- The observer cannot see 1,409 of 4,193 samples in the short arm, about one in three. Every one of the 5,685 samples in the long arm is visible to this camera. The sampled arm windows use X above −9 km, with Y below −17.5 km or above −14 km respectively. They deliberately omit the confluence. The wider fork selection uses X above −23 km.
- The central azimuth profiles independently intersect 3,913 lines across the raw grid. Over 2,308 sites on the fork, median distance to the first crossing above 6.70° is 21.49 km and median rise is 2.55 km. Some are sheltered by much closer ledges. Others rely on the far ridge tens of kilometres away. The profiles use grid-column crossings and omit any intervening peaks.

## Review of the reference build

In fixed sample windows, encoded brightness on the central spur agrees within one level of L3. Median silver falls from 84 to 78 on the upper arm and 86 to 75 on the lower one, where the new crest hides more ground. The edge is thinner and dimmer, the rear wall darker, the right shoulder broader and the left pocket more separated. Individual pits move. Denoising softens the finest shaded texture. The matched view keeps highlights in range. Fixed exposure pushes at least one 8-bit channel to 255 on about 0.75% of the higher-light view and 1.59% of the overhead view. Use the unlit view to check the underlying variation there.

## Rebuild

Run from the repository root with the `tool`, `work` and `PYTHON` variables from the [map instructions](../README.md#rebuild-the-maps). The map bake itself is optional. Tested with Apple Clang 17.0.0, arm64, Blender 5.3.1 CPU Cycles and bundled NumPy, Node 22.17 with pngjs 7, Python 3.12 with NumPy 2.5.5 and Pillow 13. Defaults use three threads, 36 samples at 1,536 × 1,024 on frame 1 and 18 samples at 1,248 × 832 on the other shaded views. Frame 4 uses six samples and no denoiser. Leave the original intact by using a fresh output directory.

```sh
pnpm install --frozen-lockfile
export BLENDER="${BLENDER:-blender}" DEVICE=CPU
export SCRATCH="$work"
trial="$work/local"
THREADS=3 bash "$tool/local/build.sh" "$trial"
THREADS=1 REBUILD_THREADS=2 bash "$tool/local/verify.sh" "$trial"
"$PYTHON" -B "$tool/local/tones.py" "$trial" docs/planet-art/trappist-1h/approved/L3.png
```

Set BLENDER or CXX for alternative executable paths. An abbreviated preview uses `PACK=0 WIDTH=960 SAMPLES=10 PITCH=.09 VIEWS=matched bash "$tool/local/build.sh" "$work/quick-local"`. The scene generator follows the mesh construction and frame-marker pattern in g’s last-spur example. With the reference settings, [verify.sh](verify.sh) reopens the packed scene with auto-execution disabled, checks the embedded sources, hashes the actual terrain attributes, verifies every camera position and light direction, casts the rays and renders frame 1. It then recompiles from the source into a separate directory and regenerates the frame. [compare.mjs](compare.mjs), adapted from g's margin study, compares the mesh and view settings and writes PNG byte hashes and decoded little-endian RGB hashes. [profiles.py](profiles.py) validates the raw grid hash before measuring rise and run.

### Recorded result

The original three-thread Cycles frame, fresh single-thread reopen and independent two-thread build match exactly at all 4,718,592 RGB samples. Their compressed image streams also match. Only the PNG text chunks differ. The strict comparison requires zero changed samples on the tested system. Alternative Blender versions, processing devices or compilers may produce different values. The `matchesReferenceGrid` field in `validation.json` reports whether the raw terrain grid matches [the recorded digest](../reference.json).
