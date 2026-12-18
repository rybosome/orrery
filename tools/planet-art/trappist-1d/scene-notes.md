# The Cleft in Orrery

Run these checks from the repository root with Node 22, the locked dependencies and Playwright Chromium. Set `out` to a completed map build. Each command needs a fresh destination. In a standalone build, run the copies in `src/` and set `ORRERY` to the checkout or pass `--repo`.

```sh
tool=tools/planet-art/trappist-1d
out="$HOME/OrreryArt/d-cleft"
node "$tool/preview.mjs" --maps "$out/web/4k" --blender --warm --tint c6e2ff \
  --views matched,focus,wedge,quarter,reverse --out "$out/check-material"
node "$tool/preview.mjs" --maps "$out/web/4k" --blender --warm --tint c6e2ff \
  --startup --views matched,focus,distant --out "$out/check-startup"
node "$tool/scene-check.mjs" --maps "$out/web/4k" --out "$out/check-app"
```

## Direct material and app checks

[Preview](preview.mjs) runs the material viewer in a temporary copy. Use `--blender` for the comparison cameras. At quarter phase the camera moves 46° west and the star stays fixed. Compare the northern crater and bend against the matched view. The default light is neutral. `--warm` uses the TRAPPIST-1 light, and `--tint c6e2ff` applies d’s cool texture tint. Leaving out the tint gives a white control. `--startup` presents the first-frame textures alone.

[Scene check](scene-check.mjs) builds a **disposable copy of the integrated scene**. It reads d’s existing configuration, copies the selected maps into the scratch build and runs the WASM prebuild and Vite production build. At 4K the original scene source is used verbatim. For a 6K trial the only scene change in the copy is d’s three texture URL suffixes. The script serves the build on loopback, checks the hashes of the maps and startup images and tests the app in Chromium. `--offset-deg`, `--normal-scale` and `--tint` are assertions about the live renderer. Run `pnpm assets:check` in the repository separately for attribution and inventory.

- The selected meridian is 46.124°W. A 43.876° eastward texture offset brings 90°W in the atlas to the center. At the playback midpoint the star lies near 2.124°W, giving 44° phase. The focus camera stands about 14,380 km from center with the planet filling 80% of the canvas height. Its field of view and framing differ from the matched Cycles view.
- [WebGL observations](scene-probe.mjs) record the geometry, matrices, tint, normal scale, light, uploads, refinement and postprocessing. The full app includes the kernel, lens transition and scene-wide color response.
- The test focuses d from the initial view of b and saves a share link. On restore the test holds back the three large maps (`startup.png`), releases the albedo first (`albedo.png`), then releases the remaining maps (`restored.png`). Compare to `focus.png` and inspect `scene.json`. A second restore runs unthrottled. End-to-end mode for `no-post.png` also changes the sky and disables antialiasing.

## Startup and transfer

[Scene mips](scene-mips.mjs) accepts the same `--maps`, `--out` and `--repo` options. It uses the app’s mip generator and records per-channel results in `mips.json`. Exit code 2 marks a decoder failure. The 8K trial records this result separately so the review can still compare direct previews.

| Atlas | Transfer | Estimated RGBA8 storage with mipmaps | Startup result on reference build      |
| ----- | -------: | -----------------------------------: | -------------------------------------- |
| 4K    | 14.23 MB |                              128 MiB | Passed                                 |
| 6K    | 32.35 MB |                              288 MiB | Passed                                 |
| 8K    | 57.84 MB |                              512 MiB | Both JPEGs exceeded the decoder budget |

The estimates cover three textures, excluding staging buffers, geometry, other bodies, postprocessing and driver overhead. An 8192 × 4096 4:4:4 JPEG requires 384 MiB of coefficient blocks and 96 MiB of component planes in the [decoder](https://github.com/jpeg-js/jpeg-js/blob/v0.4.4/lib/decoder.js). A 128 MiB RGBA allocation takes this beyond the 512 MiB default before the final RGB scratch space. Chromium can display these JPEGs in a direct preview. The app’s build still needs the startup images. Keep the generator limits intact when testing.

## Twilight experiment

The renderer applies its geometric twilight mask to `diffuseColor.rgb` just before `lights_fragment_begin`. In [Three r160](https://github.com/mrdoob/three.js/blob/r160/src/renderers/shaders/ShaderLib/meshphysical.glsl.js), [lights_physical_fragment](https://github.com/mrdoob/three.js/blob/r160/src/renderers/shaders/ShaderChunk/lights_physical_fragment.glsl.js) has already copied that reflectance into `material.diffuseColor`. Direct and indirect diffuse light use the earlier copy. This helps explain why the dark hemisphere stays visible when the star changes sides.

`--test-terminator` moves the mask before that copy in a temporary preview and records a separate shader hash. In the full build, compare `orrery-warm/quarter.png` and `experiment/quarter.png` in the gallery. The app checks retain the shipping shader. Keep the albedo independent of illumination.
