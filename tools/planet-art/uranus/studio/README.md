# Uranus · Rebuild the studio and compare views

[Weather generator](../README.md) · [Camera guide](START.md) · [Camera and lighting data](views.json) · [C22b illustrations](../../../../docs/planet-art/uranus/README.md)

## Blender

Run the [weather build](../README.md) first. Keep `work` set to that external output directory. The following commands run in a fresh background process from the repository root. The reference version is Blender 5.3.1.

```sh
export URANUS_BAKE="$work"
studio=tools/planet-art/uranus/studio/uranus.py
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python "$studio" -- build north150 north brow cloud188 limb thread-crop
URANUS_STUDIO_OUT="$work/reopen" blender --background --factory-startup --disable-autoexec \
  "$work/studio/Uranus-C22b.blend" --python-exit-code 1 --python "$studio" -- reopen north150
```

Open `$work/studio/Uranus-C22b.blend` and press F12 at frame 1. The packed fields, ring profile and node groups are editable. Set the resolution shown on each camera when switching views. Move the keyed Sun empty to relight the globe. Solid viewport shading fills the ring sheet. Use the Cycles render with its compositor to judge coverage.

The build verifies the decoded packed fields against the master, the original ring profile digest, both meshes and all 50 camera and light settings. Look in `audit.json` and `frames/` under each output directory. Compare the decoded 16-bit pixels between builds on the same Blender version. File metadata can change. Sampling along the silhouette and thin rings differs between Cycles and WebGL.

## Viewer

Start the shipped material in one terminal. Run the second command in another terminal from the same checkout after the server starts. Install the project’s Playwright Chromium if needed.

```sh
pnpm planet:preview --body URANUS --no-open --port 47441
node tools/planet-art/uranus/compare.mjs 47441
```

The check restores the recorded viewport, camera, Sun, layer and display for each approved illustration. It compares the rendered canvas with the original C22b PNG in RGB8, excluding pixels where green falls below 3 in both images. It flags RMS at or above 2 levels or a 95th percentile above 2. The reference Metal run measured RMS from 0.130 to 0.423. Look at the limb and transit at native scale if the GPU or browser changes.

The historical [material sketch](portrait.glsl) used `UINDEX 2` on the standard oblate globe at revision `7f6a240`. The [current renderer](../../../../src/scene/Uranus.ts) samples the generated fields. The [Sol test](../../../../e2e/uranus.spec.ts) checks the live camera, streaming, northern contrast and inspector separately.
