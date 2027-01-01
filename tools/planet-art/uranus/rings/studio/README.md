# Uranus rings · Rebuild the Cycles studio

[Camera controls](START.md) · [M material](../M.json) · [Views](views.json) · [C22b weather generator](../../README.md) · [Approved views](../../../../../docs/planet-art/uranus/README.md)

## Build and reopen

Start at the checkout root with the project dependencies installed. The [weather build](../../README.md) writes a 128 MiB float master to a fresh external directory. If that build is already complete, keep its `work` path and start at the export line. The following commands use Blender 5.3.1 on the command path and run in separate background processes.

```sh
work=$(mktemp -d)
node tools/planet-art/uranus/release.mjs "$work"
export URANUS_BAKE="$work"
studio=tools/planet-art/uranus/rings/studio
blender --background --factory-startup --threads 4 --disable-autoexec --python-exit-code 1 \
  --python "$studio/reference.py" -- build arrival north150 shadow
node "$studio/verify.mjs" "$work/rings"

URANUS_STUDIO_OUT="$work/reopened" blender --background --factory-startup --threads 4 \
  --disable-autoexec "$work/rings/Uranus-rings-M.blend" --python-exit-code 1 \
  --python "$studio/reference.py" -- reopen north150
node "$studio/verify.mjs" "$work/reopened" north150
```

The [builder](reference.py) saves a self-contained `Uranus-rings-M.blend`, writes `audit.json` and renders the named shots as transparent RGBA float32 EXRs in `linear/`. Omit the shot names to build and audit only. Use a fresh `URANUS_STUDIO_OUT` for another build. The [verification script](verify.mjs) compares decoded channels, including opacity, to the archived renders of first focus, the 150-pixel globe and eclipse. Those hashes use the project's Three.js EXR loader, little-endian float32, Blender 5.3.1 and CPU Cycles on Apple silicon. Different processors and renderers can change floating-point rounding or sample patterns.

## Inspect the model

Open the packed file and press F12. The native materials, oblate figure, lamp, periapse and cameras work with automatic script execution disabled. The [shared helper](../../studio/native.py) constructs the same C22b cloud response as the [historical studio](../../studio/README.md) through its soft shoulder. This edition traces the finite solar lamp through the ring onto those clouds. The shadow on the ring comes from the unobscured segment of the Sun above the oblate horizon. The material integrates extinction and scattered light separately over each of 32 Epsilon intervals and nine circular inner strands. A 0.277-pixel Gaussian prefilter combined with the camera's box sampling approximates the viewer's 0.40-pixel standard deviation.

Frames 1–27 follow the stills in [views.json](views.json). Frame 28 is a withheld comparison. The six-second descent occupies frames 29–173 inclusive at 24 fps. It rotates the eye and camera together from arrival toward IAU north by 16.597° with a cosine ease, keeping the Sun fixed. Render any step by name, for example `orbit-072`. Select the resolution in the camera name when changing views manually. The script checks the packed weather digest, mesh radii, lamp, periapse and image projection for all 173 poses. Coordinates in each report use IAU_URANUS, observer positions in km, solar angular radius in radians and ET in TDB seconds past J2000. The studio keys those poses. The [viewer](../../../../../src/scene/UranusRings.ts) computes the orbit at arbitrary dates.

## Compare the two renderers

The independent renders include the planet, foreground and shadows. The surrounding sky belongs to Sol. For a sky comparison, add the matching linear sky multiplied by one minus EXR alpha to the EXR color before sRGB encoding. Ordinary Sol screenshots include a 17-pixel border around the 1406 × 926 canvas. The off-axis and motion frames use the canvas alone.

Expect darker foreground over bright clouds in Cycles. Its transparent closure combines both layers in linear light. The viewer keeps M's calibrated display treatment over the existing globe. Cast shadows can show sampling noise, and the projection filter can extend beyond the carrier near edge-on. The scattered source uses the central solar elevation near equinox. The lamp still traces a finite disk for the cast shadow. Both models omit secondary illumination.
