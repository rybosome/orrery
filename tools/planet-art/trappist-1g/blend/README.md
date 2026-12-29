# The Comb in Blender

Run from the repository root after the [numerical bake](../README.md#rebuild-and-verify-the-maps), using the same `tool`, `work` and `PYTHON`. Set `BLENDER` to the Blender 5.3.1 executable. Rendering defaults to CPU. Export `DEVICE=METAL` on a compatible Mac to use the reference device type.

```sh
export BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
bash "$tool/blend/render.sh" "$work/release" "$work/quick" 864 5 matched,window,edge,far
bash "$tool/blend/portfolio.sh" "$work/release" "$work/frames"
```

The portfolio renders the physical relief, reopens the packed file and saves additional 2.5× relief views under `enhanced/`. Each command uses a fresh output directory and runs Blender in the background with auto-execution disabled. For individual runs, add `--save` to pack a scene, `--global-only` to exclude both surveys or `--frost 0` to disable procedural bump.

Open `$work/frames/TRAPPIST-1g.blend`. The sphere, twelve input textures, lights, cameras and editable paths are packed. No embedded script needs to run. Press F12 to render the opening view in Cycles. The solid viewport shows unlit global color for navigation. The render adds the nested surveys, relief and lighting.

There are two scenes sharing the same objects. **1x1 / Globe** opens on frame 1. Switch to **3x2 / Ice** for the wide views, which start at the camera matching R1. In either scene, the frame numbers are the same. Use the timeline markers or the table in Blender’s Text Editor under “00 / The Comb”. The Sun moves with the chosen view. Move and key it to change illumination. Keep the globe at its origin. The +X axis is 0° east and +Z is north. Longitude increases toward +Y.

## Finding a view

- **Matched** looks toward 50.91032° W on the equator from 4.3 radii. The opening star is at 1.08968° E, 52° from the viewer. The disk occupies 91% of the frame height. **Distant** moves away. **Day**, **quarter**, **east** and **west** move the observer with the star fixed.
- **Full**, **grazing** and **reverse** hold the matched camera and move the star. **Far**, **north**, **south**, **seam** and **seamDetail** light the opposite hemisphere, poles and wrap meridian for inspection.
- **Window** retains the matched observer, pointing direction and star. Its lens projects exactly the 420 × 280 section at (233, 661) of the fitted C3b disk. The assumed disk diameter is 1,136.806 pixels and its center is (626.738, 631.062), measured from the upper left. The equivalent focal length is half the disk diameter times √(4.3² − 1). The center shifts by (−183.738, −169.938) pixels, right and up positive. This camera uses the same rays as the globe crop, with finer sampling and true terrain heights.
- **Region**, **approach** and **edge** look down over the confluence and the tip. Their tangent-plane widths are 4,800, 1,700 and 580 km. **EdgeLow** and **edgeReverse** look down on 192 km of the hook with opposing grazing lights. **JoinStep** frames the 7,200 km chart. **JoinEdge** and **joinBack** check the 1,350 km inset in both light directions.
- **Flight**, **raking** and **backlight** share an oblique camera aimed at 81.97° W, 12.5° S on the outer flank of the hook. It looks on a 14° bearing from 64 km above the sphere with a 141 km setback. The first uses the opening star. The others test opposing low light. The separate L1 study explores relief at a much smaller scale. The **clay**, **clayEdge** and **albedo** renders use diagnostic material overrides. Select the corresponding Review material on the globe for manual checks.

## Editing the terrain

Reveal **Ice geography** using the eye in the Outliner. Select a path and move its knots in Edit Mode. The Geometry Nodes modifier displays a projected guide on a spherical shell. Its optional width markers use the widths at bake time. The guides join the knots with chords. The numerical source smooths open paths and adds terrain detail at bake time. The hidden guides stay out of all renders.

Maintain the original identifiers, curve types and closed status. Use the custom properties `width_km` and `strength` to change open path widths and amplitudes. Edit the closed rock outlines by moving their knots. Changes require an external bake. Save a new project revision as `$work/edited.blend` and export the guides to a fresh file.

```sh
"$BLENDER" -b --factory-startup --disable-autoexec "$work/edited.blend" \
  --python-exit-code 1 -P "$tool/blend/guides.py" -- --export "$work/edited.json"
bash "$tool/rebuild.sh" "$work/edited-release" "$work/edited.json"
```

Recheck gradients, anchor positions and the two chart boundaries after moving any major feature. The custom **height_gain** property on the globe itself changes displacement and tangent gradients immediately. Use 1 for true model scale. Higher settings are visual aids.

## Check the reopened project

Inspect `cameras.json` and `renders.json` in the frames directory. The [reopen script](reopen.py) checks both scene formats, the shared object set, camera transforms, light direction and size, gain drivers, image data and color spaces. It projects 25 reference rays through Blender’s camera matrix and exports the editable paths for comparison with the embedded original. The [image comparison](compare.cjs) reads every RGB sample at original depth. Review `reopen/reopen.json` and `reopen/compare.json`. Tiny numeric differences can occur across devices or runs.

## Surface and light

A welded shell of 24,576 quads uses camera-adaptive subdivision. The material corrects for Catmull–Clark shrinkage before adding signed radial heights. The reference radius is 7,204 km. Input elevations cover ±8,192 m at 16 bits. The normal maps encode four times the geographic slope to preserve low gradients. The shader divides this out at physical scale. A separate fine-grain bump fades away between 400 and 1,450 km from the camera.

Body direction drives east-positive equirectangular sampling. A latitude guard prevents the cubic height lookup from mixing opposite poles. Gnomonic charts centered at (66.8° W, 14.5° S) and (78.06° W, 13.71° S) share the globe’s tangent frame. Their transitions use a fifth-order blend between 38.5% and 49.5% of chart width from center on each axis. The hook chart takes precedence.

The white-balanced Sun spans 1.362017°. The shader mixes diffuse and 7% Lommel–Seeliger response. A power of −0.49 applied to the spherical illumination cosine, clamped below at 0.075 before exponentiation, keeps the broad ice readable in low light. The local slope still governs direct lighting. A cool fill approximates light reflected by adjacent ice and uses 24.5% of the illumination budget. It follows the star and fades out at the nightside. A shading term on the material’s emission socket implements that approximation. It adds no permanent light to the surface maps. Set `--sky 0` to test direct light alone. The clay and unlit materials omit the fill. The dielectric index progresses from 1.31 for snow to 1.51 for dark rock, keyed to unlit reflectance. All photometric choices are illustrative. The web renderer uses its own star, twilight profile, mesh and tone mapping.
