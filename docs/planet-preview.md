# Live planet material preview

Frame a lava front, rebake it in Blender and inspect the change under the same light. The preview runs locally with Orrery's [planet mesh](../src/scene/BodyMesh.ts) and [Sol lighting](../src/scenes/sol.ts). It needs no Blender connection, SPICE kernels or scene registration.

The [planet art workflow](planet-art/README.md) shows how to compare the preview with an approved concept, Blender renders and previous bakes. The [TRAPPIST-1 b example](../tools/planet-art/trappist-1b/README.md) includes automated polar, seam, close and distant views. The [TRAPPIST-1 c workflow](../tools/planet-art/trappist-1c/README.md#check-the-shipping-material) also tests the warm system light and the small textures loaded for the first frame.

The [TRAPPIST-1 d workflow](../tools/planet-art/trappist-1d/README.md) compares the same maps under neutral light, the warm star with white tint, and the warm star with the scene tint. It also measures resolution changes at a fixed camera and tests the actual viewer with a restored share link.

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
