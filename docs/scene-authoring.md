# Scene authoring

Orrery loads one scene per navigation. A scene declares its SPICE kernels, coordinates, renderable bodies, primary light, playback coverage, and viewer defaults. The viewer reads the same definition for geometry, rendering, camera presets, and share restoration.

Sol uses shared NAIF assets. TRAPPIST-1 and Kepler-47 use custom system packs. Registration enables direct links independently of Star Atlas destinations.

- [Sol definition](../src/scenes/sol.ts)
- [Sol bodies and appearance](../src/scenes/solBodies.ts)
- [TRAPPIST-1 definition](../src/scenes/trappist1.ts) and [kernel release](../custom-kernels/trappist-1/release.md)
- [Kepler-47 definition](../src/scenes/kepler47.ts) and [kernel release](../custom-kernels/kepler-47/release.md)
- [Scene contract and validator](../src/scenes/sceneDefinition.ts)
- [Scene catalog](../src/scenes/sceneCatalog.ts)

## Add a scene

1. Create a TypeScript definition under `src/scenes/` and check it with `satisfies SceneDefinition`. Give the scene a stable URL slug such as `my-system`.
2. Put the scene’s approved kernels and maps under `public/static/`. Define the ordered pack with `kernels.custom(...).pick(...)`. Use distinct virtual kernel paths and keep intended load precedence. The viewer resolves relative asset URLs against Vite’s deployment base.
3. Choose a common SPICE frame and observer. For each body, declare a stable viewer `id`, its actual SPICE `body` target, radius in kilometers, and optional body-fixed frame. Preserve any physical NAIF ID used for inspector metadata separately from the ephemeris target. Sol, for example, queries Jupiter’s barycenter (5) and labels it with Jupiter’s physical metadata (599).
4. Choose a continuous UTC coverage interval for the entire pack and an initial epoch in ET seconds. The viewer converts the endpoints using the scene’s LSK. Check actual position and frame queries at both endpoints and several interior times. SPK segment bounds are in ET, so a UTC timestamp with the same calendar fields can fall outside the segment.
5. Set the primary light, startup camera focus, scale presets, and any per-body home poses. Add guide specifications to bodies that need them. Each guide declares a SPICE center, span, and refresh interval. A center can be absent from the rendered roster. Supply a period only when the path describes a periodic orbit.
6. Register the definition in `sceneCatalog.ts` after the checks below pass. Keep the scene and body IDs stable so existing v2 links can continue to resolve.

For a scene that needs its own SPICE data, see [Custom SPICE kernels](../custom-kernels/README.md) for the research, build, and release layout.

## Appearance and alignment

For bodies with research notes, add `research` to the scene body definition. In Sol, `artworkLabel` identifies the entry under **Help → Sources & credits**. For bodies with a field guide, the inspector shows the label beneath the name. Describe what telescopes measured in `observations`, the choices that connect those measurements to the scene in `assumptions`, and the invented details in `interpretation`. Link the measurements and model choices to their respective sources. See the [TRAPPIST-1 examples](../src/scenes/trappist1Research.ts).

Set each body’s surface color and optional textures, roughness, and atmosphere. Maps use a right-handed body-local frame with north at +Z. A positive `textureLongitudeOffsetRad` rotates the surface texture geometry around body-local +Z before the SPICE body-frame orientation is applied. Frame axes continue to show the SPICE orientation. Cloud maps inherit the same fixed alignment by default, and a drift rate of zero keeps authored cloud landmarks fixed.

Mark each star with `kind: 'star'` and declare its surface color, emission and bloom. All stars use the stellar radius multiplier. Choose one as the primary light and the target of **Face the star**. The point light follows its ephemeris position, while optional terminator effects receive the direction from each body to the star. The viewer uses constant visual light intensity.

For detailed 2:1 maps, `surface.highDetail` opts into a 96 × 48 sphere with clamped latitude and up to 16× anisotropy. Check the limb and both poles with the real renderer. The default 48 × 24 sphere and texture sampling remain available for less detailed bodies.

A scale preset can supply a fixed camera pose or a function of viewport aspect and vertical field of view in degrees. Kepler-47 uses the latter to orient the long axis of the overview vertically on narrow screens. The fit follows a viewport resize until the user moves the camera. Saved links preserve the resulting pose. A preset may suggest an `orbitPaths` default. The user's guide choice or a saved view takes precedence.

Keep kernel axes distinct from the camera controls. Sol encodes camera angles about +Z in J2000. Both transit models use +Y for the camera and +Z toward the observer. Their physical poles differ. TRAPPIST-1 uses +Y and Kepler-47 uses a pole close to −Y. North-up views can therefore have a half turn of camera roll. Route orbit input through `CameraController.orbit` so mouse, touch and keys use the same screen directions. Pan uses the final camera quaternion.

Set `viewer.orbitalNorth` to the unit normal of the orbital plane in the kernel frame. The camera uses this vector to orient the planet and star together, independently of the controller’s `orbitUp`. Use the shared `CAMERA_LIMITS` so each slider position maps to the same physical distance across systems.

At true size, the initial planet faces its star on arrival, on reset and when selected again. The camera samples the star direction once. Playback leaves the camera inertial. The shorter field spans 30,000 km at the target or four planetary radii for larger bodies. Explicit snapshot poses take precedence.

Set `focusLongitudeRad` on a body with a fixed frame to show a specific meridian when it gains focus. Provide the east longitude in the body frame **after** any texture alignment. The camera looks toward the equator with north up, fitting the disk to 80% of the shorter viewport dimension. This pose is computed once from the current spin and scale. The **Surface** button also offers this view for the initial planet, whose arrival otherwise takes precedence.

The [TRAPPIST-1 scene](../src/scenes/trappist1.ts) uses three atlases centered on 90°W. Rotate them east by 37° for b, 51° for c and 43.876° for d. Their focus meridians are 53°W, 39°W and 46.124°W respectively. Keep the source albedo unlit. Check any material tint under the actual scene light and postprocessing. A saved view can change which maps load first. Test a cold arrival on each textured body, compare the startup and final views and verify every full-size channel and any startup mips in [the hosted check](../scripts/check-hosted-routes.mjs).

[The Breakwater on e](planet-art/trappist-1e/README.md) uses body-fixed longitude without an atlas offset. The observer starts at 51.516908°W for a 52° phase at initial playback. Keep the weather fixed to the same meridian as the ground. A separate liquid mask and cloud samples along both rays control the reflection. Eight global previews load together before the eight full maps. The six strait survey fields load only on approach. See the [camera and loading checks](../tools/planet-art/trappist-1e/viewer/README.md).

[The Offset on f](planet-art/trappist-1f/README.md) centers the ice step at a 52° phase with the observer at 52.145916°W. Keep the atlas in physical east longitude. Generate a 512 × 256 preview for each global field, including the smaller roughness map. The [viewer checks](../tools/planet-art/trappist-1f/viewer/README.md) hold back the full maps to inspect the first frame, then restore the documented camera and compare the disk.

[The Comb on g](planet-art/trappist-1g/README.md) puts the observer at 50.91032°W with the star at 1.08968°E at the midpoint of playback. Compare at 52° phase with north up and no longitude shift. Keep the 512 × 256 previews for all three maps, including files below the usual size threshold. [Check the hook](planet-preview.md#inspect-the-comb) before and after the full maps load.

[The Missing Rim on h](planet-art/trappist-1h/README.md) puts the observer at 52.32373589°W with the star at 0.32373589°W at the midpoint of playback. Keep north up, 52° phase and no longitude shift. Under the warm star use a surface tint of `#cee5ff` and normal strength 1.75. Generate 512 × 256 previews for all three maps, including the small roughness JPEG. [Inspect the broken rim](planet-preview.md#inspect-the-missing-rim) and the three western hollows as the full maps arrive.

For a three-quarter portrait set `daylightPhaseDeg` between 0° and 90° on a planet, leaving its home pose and focus longitude unset. A fixed frame supplies the pole when available. For plain spheres such as Kepler-47 d and c, orbital north sets the camera roll. On ordinary focus or reset, Venus and Sol's four giants use 40° with sunlight from the right. Venus also sets `daylightNorthDeg` to −21°, tilting projected north to the left. Positive values lean right. Its 6,121.8 km cloud deck sets framing while the body radius stays 6,051.8 km. The disk fits 76% of the shorter dimension or shrinks to keep the projected rings within 86% of both dimensions. The camera retains the sampled light and pole when an untouched view resizes. Playback, free orbit, explicit share poses and **Face the star** remain independent.

### Giant figures and rings

Keep the mean radius in the scene and specify the equatorial and polar radii of the one-bar figure separately. Use the radii in the bundled NAIF PCK. The mesh has its own oblate vertices, normal-based planetographic latitude, and a north pole along local +Z. Ring radii remain multiples of the mean radius. Collision bounds and label placement use the equatorial extent.

The [legacy radial textures](../scripts/ring-coverage.mjs) encode azimuthally averaged coverage. Keep them for the coverage-only material and historical studio comparisons. Saturn and Uranus have separate lighting models in Sol.

For Neptune, use `giantClouds` with `profile: 'neptune'` and a [registered pair](../public/static/textures/planets/README.md#neptune--august-1989) at each level. Preserve the 90° E storm longitude in the weather itself. The [shader](../src/scene/neptune.glsl) intersects rays with the one-bar figure to filter the limb and wraps longitude derivatives at the map seam. The [vertex shader](../src/scene/neptuneVertex.glsl) and fragment shader use Neptune’s radii directly. Keep those ratios in sync with the figure. The material uses its own slant paths and phase response. Retain the shared loading, daylight camera and body rotation. A missing startup pair leaves a blue-green globe. A failed upgrade retains the previous complete pair.

For Uranus, use `uranusWeather` with a required preview and optional medium and full URLs. Each points to one linear 2:1 RGB PNG with north at the top. Longitude wraps at 180° E. See the [packing scales](../tools/planet-art/uranus/README.md#field-layout) and [shader](../src/scene/uranus.glsl). The [material](../src/scene/Uranus.ts) evaluates phase at the body center and illumination per fragment. An analytic haze and collar remain available if the preview fails. A failed detail transfer preserves the current level. Keep the legacy ring bounds for camera fitting. The [Uranus ring carrier](../src/scene/UranusRings.ts) extends past 51,500 km to accommodate the ellipse and filter support. Its [shader](../src/scene/uranusRings.glsl) supplies both the sheet and the cast shadow. Provide absolute ET, the world Sun direction and physical Sun distance in km before scaling. Enable the radiance layer in both viewers. The globe retains the C22b camera input. The ring sheet contributes premultiplied scattered light and the fraction of background blocked. [Check both crossings and the descent](../tools/planet-art/uranus/rings/README.md).

For Saturn, supply a linear `beam` table alongside `color` and `optics` at every giant map level to select the [coupled material](../src/scene/Saturn.ts). The [shader](../src/scene/saturn.glsl) uses the equatorial plane over 66,500–141,500 km, including faint extensions on each side of the main rings. Keep the C–A bounds for camera framing. Each group loads and switches atomically. Use a power-of-two width of 128 to 8192 and 68 rows. Preserve the two 34-row blocks of prefiltered data and disable ordinary mipmaps. Rows 0–31 store angular transmission, its moment and a precision residual. The last two store visible color and scattering parameters. Block two stacks all smaller widths horizontally.

The globe, tangent haze and sheet share one body transform. Supply the physical Sun distance before scene scaling. The renderer combines the three surfaces in linear light with scene depth preserved, then applies the camera curve once. The camera, label occlusion and picking rays include the radiance layer. The haze and rings ignore picking.

Use white texture tint for calibrated maps. The surface color remains available while waiting for a texture. For an opaque atmospheric boundary, the [full-body preview](planet-preview.md) can exercise intrinsic color, coverage, in-scatter, optical depth and matched texture groups. The reference optical coefficients and optional atlas bounds in the shader are calibrated for Jupiter and require a new fit for each atmosphere.

## Validate and release

- Run `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build`, and `pnpm e2e`.
- Extend the real-kernel coverage test to exercise the declared body targets and fixed frames. Check guide placement and coverage edges, including any center without a visible body. At a fixed epoch, switch camera focus and check that the planet’s lit hemisphere stays fixed.
- Verify direct navigation to the registered route, a v2 link generated by that scene, and both released Sol v1 URL shapes. Verify that the scene ID in the v2 payload matches the URL. Check that deep links fetch the JavaScript bundle, kernel and WASM bytes, and textures.
- The Pages deployment workflow checks routes and asset responses after deployment. For a preview protected by Cloudflare Access, it verifies the same build with Wrangler’s Pages runtime. Production smoke checks run against the public site after the deployment from `main`.

Sol v1 aliases and defaults are part of the released wire format. Keep them in the snapshot reader when changing scene data. V2 links store a scene ID and scene-local focus ID. They use the currently deployed version of that scene’s assets and kernels.

During the Sol rollout, the release with the v2 readers is the rollback point for the homepage and writer cutover. If the cutover needs to be reverted, deploy a build that can still open the v2 links users have already shared.
