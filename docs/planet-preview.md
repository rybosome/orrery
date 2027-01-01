# Live planet material preview

Frame a lava front, rebake it in Blender and inspect the change under the same light. The preview runs locally with Orrery's [planet mesh](../src/scene/BodyMesh.ts) and [Sol lighting](../src/scenes/sol.ts). It needs no Blender connection, SPICE kernels or scene registration.

The [planet art workflow](planet-art/README.md) shows how to compare the preview with an approved concept, Blender renders and previous bakes. The [TRAPPIST-1 b example](../tools/planet-art/trappist-1b/README.md) includes automated polar, seam, close and distant views. The [TRAPPIST-1 c workflow](../tools/planet-art/trappist-1c/README.md#check-the-shipping-material) also tests the warm system light and the small textures loaded for the first frame.

The [TRAPPIST-1 d workflow](../tools/planet-art/trappist-1d/README.md) compares the same maps under neutral light, the warm star with white tint, and the warm star with the scene tint. It also measures resolution changes at a fixed camera and tests the actual viewer with a restored share link.

For [TRAPPIST-1 e](planet-art/trappist-1e/README.md), [follow the reflection of the star](#inspect-the-breakwater) across the water and check how each cloud layer hides it.

For [TRAPPIST-1 f](planet-art/trappist-1f/README.md), [inspect the step](#inspect-the-offset) in full light and trace the two large plates as the shadows return.

For [TRAPPIST-1 g](planet-art/trappist-1g/README.md), [follow the ice](#inspect-the-comb) around the hooked spur and check the dark divide under reversed light.

For [TRAPPIST-1 h](planet-art/trappist-1h/README.md), [trace the broken rim](#inspect-the-missing-rim) across the dark plain and zoom in on the western frost pockets.

## Try it with Mars

After `pnpm install`, run this from the repository root.

```sh
maps=public/static/textures/planets
pnpm planet:preview --albedo "$maps/mars-viking-colorized-4k.jpg" \
  --normal "$maps/mars-mola-normal-2k.png" \
  --roughness-map "$maps/mars-roughness-proxy-2k.png" \
  --normal-scale 0.25 --roughness 0.9 --phase 65
```

The browser opens automatically. Use `--no-open` to print the local URL without launching a browser. Stop the server with Ctrl-C. The Mars example intentionally mixes 4K color and 2K surface detail, so expect a size warning.

Drag to orbit and scroll to zoom. The light moves with the camera to preserve the selected phase. Sweep the phase slider across the terrain and switch off **Normal map** to separate color from relief. **Reset view** restores the initial camera and phase.

## Compare two bakes

1. Point the command at your exported files. They can live outside the repository. Only `--albedo` is required.
2. Click **Freeze reference** before editing. Overwrite the selected files or replace them by renaming finished exports into place.
3. When the update time changes, toggle **Show reference** to alternate between the frozen and latest surfaces. Both share the camera, phase and normal toggle. **Release reference** frees the retained version.

The server watches the selected filenames and groups changes within 180 ms. A failed image load leaves the last good surface on screen. Fix the file in place to retry. If your exporter writes several maps seconds apart, you may briefly see maps from different bakes. The reference only lasts until release or page reload.

## Material inputs

Use equirectangular PNG or JPEG maps with matching seams and north poles. Orrery uses +Z north. The preview warns about non-2:1 maps and dimensions that differ from the albedo.

| Argument               | Meaning                                                                                                                                  |
| ---------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `--albedo FILE`        | sRGB base color without baked lighting. The material tint is white.                                                                      |
| `--normal FILE`        | Tangent-space OpenGL normals, treated as data.                                                                                           |
| `--normal-scale N`     | Nonnegative relief strength, default 0.25.                                                                                               |
| `--roughness-map FILE` | Linear roughness in the green channel. Grayscale works.                                                                                  |
| `--roughness N`        | Multiplier from 0 to 1, default 0.9. Use 1 for the map's full range.                                                                     |
| `--phase N`            | Angle in degrees between camera and star as seen from the planet. Default 65. At 0 the disk is full, at 90 half lit, and at 180 backlit. |

## Capture a review set

Install Playwright Chromium once with `pnpm exec playwright install chromium --only-shell`. Add `--capture DIR` to the same command to render four 1024 × 1024 PNGs in headless Chromium and exit. Choose a fresh directory for each bake. Existing files are never overwritten.

```sh
pnpm planet:preview --albedo public/static/textures/planets/mercury.jpg --capture /tmp/mercury-v1
```

`full.png` uses 0° phase and `grazing.png` uses 105°. `far.png` shows the opposite hemisphere and `detail.png` moves closer to the original hemisphere, both at the requested phase. Finish the export before starting capture since each view reads the maps from disk.

The preview uses a neutral white point light and ambient fill. Check final assets in their intended scene for stellar color, viewing distance and postprocessing.

## Check the whole body

Use a scene body ID to inspect its actual figure, material, light, layers and rings. This preview uses a black background and a body-fixed camera. No ephemeris kernels are required.

```sh
pnpm planet:preview --body SATURN
pnpm planet:preview --body URANUS --level full
pnpm planet:preview --body NEPTUNE --level full
pnpm planet:preview --body EARTH --phase=-34 --et 86400 --display calibrated
pnpm planet:preview --body JUPITER --albedo /path/to/color.jpg --optics /path/to/optics.png
```

**Shipped** uses the viewer’s whole-frame bloom, exposure and tone curve. **Calibrated** sends the material’s linear output directly to sRGB. The saved PNG still has 8-bit display values. ET seconds drive the material updater, including Earth’s cloud drift. Body rotation belongs to the live SPICE viewer. For fixed-weather maps, the same location looks the same at every ET.

For bodies with separate meshes for clouds or rings, **Surface only** hides the child layers. Jupiter, Saturn, Neptune and TRAPPIST-1 e have their own layer controls.

### Inspect the Breakwater

```sh
pnpm planet:preview --body e --phase 52
```

The opening view matches the [W9 benchmark](planet-art/trappist-1e/benchmark.jpg) with north up and the star on the right. The preview loads all eight global maps and six maps of the strait. In the [live scene](../custom-kernels/trappist-1/README.md) those details load in stages as you approach. The weather stays fixed throughout playback.

Switch **Layer** or pass `--layer` to inspect the same shoreline under different conditions.

| Layer                  | What to look for                                                                                        |
| ---------------------- | ------------------------------------------------------------------------------------------------------- |
| `all`                  | Both decks of clouds above the ice shelf, islands and southern continent.                               |
| `upper`, `lower`       | Keep one deck and its shadow. The high cloud crosses the narrow passage.                                |
| `cloudless`, `clear`   | Remove both decks. `cloudless` keeps the ocean reflection. `clear` removes it too. Both retain the air. |
| `noGlint`, `noShadows` | Keep both decks. Disable either the reflection or the shadows they cast.                                |
| `intrinsic`, `water`   | Inspect the surface color or liquid mask. Ice should be dark in the mask.                               |

Select **Neutral light** (`--display neutral`) for a calibrated view under near-white light with no scene tint. To hold the star still as you orbit, use `window.planetPreview.setView({ sunLongitude: 0.483092, sunLatitude: 0 })`. Watch the glint pass under clouds and vanish as it reaches the ice. For a closer look, frame the [strait](planet-art/trappist-1e/approved/H3.png) on a 3:2 canvas with the same light.

```js
window.planetPreview.setView({
  longitude: -44.85,
  latitude: -8.7,
  distance: 1.479919,
  fov: 27.278079,
  sunLongitude: 0.483092,
  sunLatitude: 0,
})
```

See [e’s production tools](../tools/planet-art/trappist-1e/README.md) to rebuild the maps. Reload the page after replacing the complete set.

### Inspect The Offset

```sh
pnpm planet:preview --body f --phase 52
```

For the approved globe, use a square viewport and set the camera in the browser console.

```js
window.planetPreview.setView({
  display: 'shipped',
  longitude: -52.145916,
  latitude: 0,
  distance: 4.3,
  fov: 29.444768,
  sunLongitude: -0.145916,
  sunLatitude: 0,
  etSec: 560649668.682,
})
```

Set `sunLongitude` to `-52.145916` for full light. Both turns of the dark seam should still read clearly. Move it to `28.854084` to catch the broken white ice in grazing light. See [the camera settings](../tools/planet-art/trappist-1f/views.json) for the regional and far-side views and [the viewer checks](../tools/planet-art/trappist-1f/viewer/README.md) for startup and close approach.

### Inspect The Comb

```sh
pnpm planet:preview --body g --phase 52
```

Use a square viewport for the globe. In the browser console, match the approved C3b framing.

```js
window.planetPreview.setView({
  display: 'shipped',
  longitude: -50.91032,
  latitude: 0,
  distance: 4.3,
  fov: 29.444768,
  sunLongitude: 1.08968,
  sunLatitude: 0,
  etSec: 560649668.682,
})
```

For the [regional comparison](planet-art/trappist-1g/confluence.jpg), keep the camera in place. Resize the viewport to 1260 × 840 CSS pixels and add `fov: 6.74105732`, `offsetX: -551.214` and `offsetY: 509.814` to the view, replacing the original `fov`. Look for the pale strip beneath the tip and the last two groups of summits.

Restore the square view with both offsets at zero. Set `sunLongitude` to `-50.91032` for full light, `-102.91032` to reverse the light or `30.08968` for grazing light. The hook should remain dark even when the shadows disappear. See [the camera settings](../tools/planet-art/trappist-1g/views.json) for the far side and [the viewer checks](../tools/planet-art/trappist-1g/viewer/README.md) for startup and close approach.

### Inspect The Missing Rim

```sh
pnpm planet:preview --body h --phase 52
```

Use a square viewport. In the browser console, match the approved M1d globe.

```js
window.planetPreview.setView({
  display: 'shipped',
  longitude: -52.32373589,
  latitude: 0,
  distance: 4.3,
  fov: 29.444768,
  sunLongitude: -0.32373589,
  sunLatitude: 0,
  etSec: 560649668.682,
  offsetX: 0,
  offsetY: 0,
})
```

For the [middle hollow](planet-art/trappist-1h/hollows.jpg), resize the viewport to 1536 × 1024 CSS pixels. Repeat the call with `fov: 1.82529660464`, `offsetX: -4842.36126316` and `offsetY: -43.07536842`. Look for a low ridge across the waist and the largest cluster of silver flecks below it on the left. The smallest pockets soften in the browser.

Restore the square viewport and the original view above. Set `sunLongitude` to `-52.32373589` for full light, `28.67626411` for grazing light or `-104.32373589` to reverse the light. The two northern outcrops should stay separate. For cast shadows, use the [Cycles models](../tools/planet-art/trappist-1h/README.md) with the [same cameras](../tools/planet-art/trappist-1h/blend/views.json).

### Inspect Jupiter

The Jupiter preview defaults to the shipped June 2019 weather. `ORRERY_JUPITER_DIR` in the environment or `.env.local` selects the local weather release. Use `--level preview`, `--level medium` or `--level full` to pin one pair. Each level contains `color.jpg` and `optics.png` or `optics.jpg`. Explicit paths take precedence. Color is decoded from sRGB and multiplied by the material’s linear scale, adjustable with `--color-scale`. Optics uses linear data for either file type. Both images need 2:1 proportions and matching geographic registration. They may have different resolutions. A regional sRGB atlas can accompany the pair via `--wake FILE` or a manifest entry for `full/wake.jpg`. The atlas has its own UV layout with clamped edges.

Select `--layer all`, `deep`, `upper`, `haze`, `clear` (no haze), `intrinsic`, `coverage` or `opticalDepth`. The last two show the stored fields. Freeze and release work as in the surface preview. Write **all selected files** on each bake, including after a failed export. The maps reload together once all filenames change and the 180 ms watcher has settled.

### Inspect mutual shadows

Run `pnpm planet:preview --body SATURN` for the [approved 2025 weather and rings](planet-art/saturn/README.md). Use `--level preview`, `medium` or `full` to compare all three fields at the same detail tier. For an external Saturn bake, use `pnpm planet:preview --body SATURN --albedo color.jpg --optics optics.jpg --beam rings.png`. The last file is a [packed angular table](scene-authoring.md#giant-figures-and-rings). Reload all three together. Use `atmosphere` for a clear view of the weather without the ring shadow, `rings` for the complete sheet, `reflection` or `through` for the two direct scattering terms and `transmission` for the fraction of background light that passes through. The two shadow diagnostics are `ringShadow` on the clouds and `planetShadow` on the sheet. White means unobstructed. Compare `direct`, `indirect` and `all` at the same exposure.

With `sunLongitude` and `sunLatitude` held fixed, move `latitude` from 26 through 0 to −26 degrees. The projected foreground changes while the shadows stay fixed on their receivers. Set `sunDistanceKm` to the physical range for solar disk size or omit it on a fresh visit for a nominal angular radius of 0.0005 radians. Use `roll` in degrees to register an off-axis camera.

### Inspect Uranus

Use `--level preview`, `medium` or `full` to load one packed weather map. Compare **Weather only** (`clear`), **Cast shadow only** (`ringShadow`), **Rings alone** (`rings`) and the normal view (`all`). The shadow view shows the globe without the foreground. The rings view hides the globe and keeps the eclipse. The [matched camera check](../tools/planet-art/uranus/studio/README.md#viewer) covers nine weather portraits and eight [M views](planet-art/uranus/rings/README.md).

To distinguish an observer crossing from solar equinox, use this setup after the full preview loads. Step the observer latitude from −2° to +2° with the Sun fixed. Then hold the eye at +12° and step the Sun from −4° to +4°. The [saved views](../tools/planet-art/uranus/rings/studio/views.json) include the two faces and an eclipse at the same January 2010 solar direction.

```js
const show = (latitude, sunLatitude, layer = 'all') =>
  window.planetPreview.setView({
    etSec: 315576066.2,
    longitude: -166,
    latitude,
    distance: 7.6,
    fov: 25,
    roll: 7,
    offsetX: 0,
    offsetY: 0,
    sunLongitude: -140.92331709,
    sunLatitude,
    sunDistanceKm: 3006454940.95,
    display: 'shipped',
    layer,
  })
show(0, 8.008) // The sheet disappears. Compare show(0, 8.008, "ringShadow").
```

Try `show(12, 0)` and then `show(12, 0, "ringShadow")`. The difference is the foreground crossing a nearly shadow-free globe.

### Inspect Neptune

Use `--level preview`, `medium` or `full` to pin a [14 August 1989 weather pair](planet-art/neptune/README.md#repeat-the-portrait). To try a new export, supply both `--albedo color.png` and `--optics optics.png`. The first stores deviations in the deep clouds. The second holds linear cloud, height and haze values. Keep the default color scale of 0.68 for v01.

At the same camera and light, compare `deep` with `upper`. The long streamer should survive closer to the bright limb than the darker storm. Use `haze` for deep attenuation, `clear` to remove both slant attenuations, `coverage` for high cloud signal and `opticalDepth` for the haze field. [Repeat the four Sol views](../tools/planet-art/neptune/viewer/README.md) to check the regular viewer with its normal sky.

### Repeat a camera

Use `--capture DIR` for the standard set or `--no-open --port 4351` to serve a sequence to browser automation. Append `?view=review` to the printed URL to hide controls. Wait for `body[data-state="ready"]` or inspect `#error` on `body[data-state="error"]`. Then set the view in the page.

```js
const geometry = window.planetPreview.setView({
  longitude: 90,
  latitude: -18,
  distance: 4.3,
  fov: 35,
  phase: -30,
  etSec: 0,
  display: 'calibrated',
  layer: 'all',
  offsetX: 0,
  offsetY: 0,
})
```

Longitudes increase eastward. Latitude is planetocentric and the vertical field of view is in degrees. Distance is measured from the center in equatorial radii, between 1.001 and 400. Offsets move the crop center in CSS pixels right and down. A signed phase places the light on the right for positive angles. Supply `sunLongitude` and `sunLatitude` in degrees to hold the light fixed in body coordinates. Setting `phase` again restores camera-relative lighting. Calls retain omitted fields and return the actual position and normalized light direction, canvas dimensions and displayed revision.

### Filter a map

The optional second argument to `mip` in [planet-mips.mjs](../scripts/planet-mips.mjs) selects area averaging. For example, `mip(path, { width: 256, format: 'srgb' })` averages in linear light, weighted by opacity. For packed data use `format: ['opacity', { opticalDepth: 0.08 }, 'linear']` when green stores the depth divided by 0.08. It averages transmission before recovering depth. Use `'transmission'` for a channel already storing transmitted fraction. The original one-argument path preserves approved rocky startup maps. Weather releases contain their own filtered levels from the high-precision authoring pipeline.

## Venus

Run `pnpm planet:preview --body VENUS` for the [daylight cloud study](planet-art/venus/README.md). The viewer starts at the weather epoch, ET 535760153.36768335, in the controlled portrait. Select full or preview resolution with `--level`. For an external paired bake use `--albedo path/to/weather.png --optics path/to/optics.png`. Both maps contain **linear data**.

Use the Cloud motion selector to compare shear, uniform drift and the frozen weather. Set ET or phase, freeze a reference, then change the view or swap maps. The layer selector isolates intrinsic color, cloud cover, optical depth, lower and upper layers, direct light, diffuse light, haze, solar transmission and sky transmission. Use the calibrated display for linear measurements. The normal shipped display applies the viewer curve.

In a capture view, `window.planetPreview.setView` accepts distance in cloud radii, longitude east and latitude north in degrees, phase, roll, ET seconds, solar longitude, solar latitude and physical Sun distance in km. For the selected near portrait set roll to 21, corresponding to north leaning left. Specifying solar longitude holds the Sun fixed during camera movement. Setting phase alone returns to camera-relative lighting. Use `circulation` values `shear`, `rigid` or `frozen`. With calibrated Venus selected, `window.planetPreview.measureVenus()` reads linear RGB integrals, the maximum green sample and the central green row from a half-float target. See [the registered checks](../tools/planet-art/venus/README.md).
