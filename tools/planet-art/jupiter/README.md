# Jupiter · the wake behind the Spot

[Approved frames and visual decisions](../../../docs/planet-art/jupiter/README.md) · [Field construction](fields/README.md) · [Blender and viewer validation](studio/README.md)

Use a fresh directory outside Git. Inputs are seven HST WFC3/UVIS OPAL frames in System III. The pipeline builds an intrinsic globe, two registered surveys, a six-map web release, and a packed Blender scene. It never samples a lit study or an app screenshot into the weather.

## Recreate the approved build

From the checkout root, use Python 3.12, Clang with C++17, FFmpeg and Blender 5.3.1. The reference build used an Apple M4 Pro. Set `BLENDER` to the Blender executable if it is outside PATH. The scene does not need an open Blender session.

```sh
work=$(mktemp -d)
tool=tools/planet-art/jupiter
python3.12 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r "$tool/fields/requirements.txt" -r "$tool/studio/requirements.txt"
"$py" -B "$tool/fields/test_pipeline.py"
"$py" -B "$tool/studio/test_pipeline.py"
"$py" -B "$tool/fields/fetch.py" "$work/observations"
"$py" -B "$tool/fields/benchmark.py" "$work/benchmark" --observations "$work/observations"
"$py" -B "$tool/fields/bake.py" "$work/fields" --observations "$work/observations" --workers 6
"$py" -B "$tool/fields/verify.py" "$work/fields" --report "$work/verification.json"
"$py" -B "$tool/release.py" "$work/fields"
"$py" -B "$tool/studio/rebuild.py" --fields "$work/fields" --out "$work/studio" --all
```

The [fetcher](fields/fetch.py) checks the input SHA-256 values. A local archive can be supplied instead. [Release verification](release.py) checks the selected files against the approved digests and the six distinct shipped JPEGs. Add `--export "$work/release"` to create a clean release separately. Full detail uses the same optics URL as medium. The on-disk web folder therefore requires no duplicate optics file.

Follow [the capture instructions](studio/README.md#capture-the-ordinary-app-and-body-preview) to run the viewer and full-body preview, including the distant phase sequence. Then run the following command from the checkout root to write a standalone local review in the studio output. The review uses the captures and local reference copies. It needs no running servers.

```sh
"$py" -B tools/planet-art/jupiter/review.py "$work/studio"
```

## Make a new pass

Keep the 2019 registration and the B3 camera fixed during comparisons. Edit [weather.json](fields/weather.json) for jet and vortex controls, [filaments.json](fields/filaments.json) for directed folds and [circulation.json](fields/circulation.json) for tracer transport inside the storm. Bake in a new location. The verification and release commands intentionally flag differences against approved output. Compare the individual stations, angular response, whole-disk color, and registered haze measurements before selecting new maps. Keep large source images, Blender files, native render sequences and review galleries outside the checkout.

The [runtime material](../../../src/scene/giantClouds.glsl), [phase fit](../../../src/scene/GiantClouds.ts), [Sol settings](../../../src/scenes/jupiter.ts) and [attribution records](../../../CREDITS.md) are part of the release. Register any newly approved images using the [asset workflow](../../../assets/README.md).
