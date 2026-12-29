# The last spur · L1 in grazing light

[L1 reference](../../../../docs/planet-art/trappist-1g/approved/L1.png) · [Globe](../blend/README.md)

This independent study brings the two ice streams down to the scale of the last exposed shoulder. A few smaller summits stand just above the ice. Follow the thinner line of debris as it wraps under the nose and fades. All shapes, lighting and material choices here are illustrative. L1 supplies the contact character, with no fixed registration to the globe. There are no image textures, external libraries or scripts required to open the scene. No part of this local mesh is loaded by Orrery.

## Inspect in Blender 5.3.1

After the [local build](#rebuild-and-verify), open `$work/margin/Last-spur.blend` and use the numbered timeline markers. The cameras switch and the Sun rotates with the frame. One Blender unit is one kilometre. Frame 1 looks down 28° from 92 km above the datum. The central field is 32 km wide. The 1.362017° stellar disk illuminates the scene from 6.84° above the local horizontal. This is slightly lower than the 8° illustrative prompt, to lengthen the broken shadows. The highest bed vertex reaches 1.705 km above the datum. The cool world fill is an artistic approximation to indirect light.

| Frame | View              | Detail                                                                                                                                                                 |
| ----- | ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1     | Grazing light     | Look for the fractured rock and its cast shadow on the far side of the ice.                                                                                            |
| 2     | Reverse           | The camera stays fixed. The light moves 180° in azimuth. The small exposed summits cast shadows toward the opposite bank.                                              |
| 3     | Approach          | A 10.5 km field around the eroded face, scree and first few shear markings.                                                                                            |
| 4     | Untextured relief | Select the Relief material under View Layer material override for this frame. Clear the override when leaving it. The batch renderer sets and clears it automatically. |
| 5     | Overhead          | Follow both traces and the isolated peaks. The Sun is 11° above the plane.                                                                                             |

## Shape and edit

The sketch coordinates in [contact.cpp](contact.cpp) describe the undisturbed ice datum. The function `pt` intersects a ray through that plane using a 196 km viewing range, then raises the surface. Coordinates are authored by hand. No illustration supplies any mesh heights, colors or shadows.

1. The highland starts with a broad raised block, an asymmetric network of spurs in `ribs`, and four broken plateaus. Each plateau interpolates a summit to an editable chain of rim vertices. Glacial truncation steepens the slope past each rim.
2. Tilted units break into ledges. Intersecting joint fields cut the faces. An eight-neighbour downslope sweep estimates earlier incision. Eight short redistribution passes spread aprons below the scarps. This is a sculpting proxy for the effects of erosion. It does not solve for sediment conservation or an erosion rate.
3. A separate ice surface rises against the foot of the rock. `bank`, `suture` and `wake` control the turn, two debris traces and local disruption. Individual markings stand for bundled zones of shear. Firn fills the gully along `chute`. Lower ribs disappear through the ice. The rock mesh extends below that intersection.
4. [sculpt.py](sculpt.py) converts both fields to editable quad meshes. It adds 18,972 seeded angular fragments to the lower bed. The Substrate vertex attribute holds linear reflectance. Fabric carries two coordinates and a blending weight for wind and stream detail. Joint fractures, wind texture and fine bumps are procedural. The Sun produces the shadows at render time.

At the reference scale the main bed grid averages about 19 m spacing around frame center and the ice grid about 42 m. Fine detail uses shader normals. The scene treats these surfaces as opaque. The talus can interpenetrate the underlying rock. The open margins are designed for the five above-surface cameras. The shoulder is blockier and darker than L1, the snow gully is narrower, and individual summit positions and shadow lengths differ. The curved trace and surrounding relief are the main visual targets.

## Rebuild and verify

Run from the repository root using the [same environment](../README.md#rebuild-and-verify-the-maps). The local build can run without a globe bake. It uses Blender 5.3.1 with bundled Python and NumPy, C++17 and Node 22 with pngjs 7. The default render is 1,920 × 1,280, 16 bits per RGB sample, 44 samples, seed 17023. Set `BLENDER` and `CXX` to change executables. Rendering defaults to CPU. Use `export DEVICE=METAL` on a compatible Mac for the reference device type.

```sh
bash "$tool/margin/build.sh" "$work/margin"
THREADS=4 PACK=0 VIEWS=matched bash "$tool/margin/build.sh" "$work/second"
bash "$tool/margin/check.sh" "$work/margin" "$work/second"
"${CXX:-clang++}" -std=c++17 -O3 -ffp-contract=off "$tool/margin/traces.cpp" -o "$work/traces"
"$work/traces" > "$work/margin/traces.csv"
```

For a fast proof use `PACK=0 PITCH=1.66 WIDTH=1056 SAMPLES=8 VIEWS=matched bash "$tool/margin/build.sh" "$work/quick-margin"`. Use the default pitch for the final. The packed file embeds the three build sources as text. A new version can be made by editing those files on disk and regenerating. The rough slopes, route and color can also be sculpted or painted on a copy in Blender.

- Local traces in `traces.csv` sample the central visible portions of both guide curves past the low outcrops, before the final fade. The [survey](traces.cpp) evaluates the continuous source before tessellation. Its inner line falls 15.20 m over 20.92 km, its outer line 27.25 m over 21.24 km. None of 1,952 guide points intersects the source bed there. These are debris bands on locally undulating ice. For example, both rise by about 5–6 m between sketch columns 700 and 800. Their ends can disappear under the bed. They do not prescribe the global drainage network or a local velocity field.
- Ray checks in `geometry.json` use the reopened mesh. Of 12,800 vertical samples, 5,317 hit exposed bed above the ice. At the remaining 7,483 sites a second ray checks terrain visibility toward the stellar center. The bed shades 1,080 sites in the grazing view and 181 after reversal. In total, 1,147 sites change state. This test omits penumbrae and loose fragments. The rendered frames include both.
- The `validation.json` report covers two runs. The scripts compare the embedded generators, mesh SHA-256, settings, camera positions and actual light directions. The four-thread regeneration matched the five-thread source field and settings. Reopened frame 1 and the independent build both differ from the first render at some 16-bit values. Maximum deviations were 198 and 175 counts respectively. No difference reached one 8-bit display step of 257 counts. Metadata and GPU sampling can affect file hashes. [compare.cjs](compare.cjs) records both encoded PNG and decoded little-endian RGB hashes.
