# Neptune v01 · 14 August 1989

[Art direction and sources](../../../docs/planet-art/neptune/README.md) · [V89b cameras and image hashes](../../../docs/planet-art/neptune/benchmark/V89b.json) · [Release hashes](manifest.json) · [Sol captures](viewer/README.md)

The [six runtime textures](../../../public/static/textures/planets/neptune-1989/) are complete. The viewer build needs no authoring tools. The following commands recreate the approved reference images, the unlit master and the paired PNGs entirely from this repository.

## Rebuild outside the checkout

Start at the repository root. The reference environment used Python 3.12.12 on Apple silicon. Allow at least 2 GiB of free storage. Use a fresh scratch directory and keep Python assertions enabled.

```sh
work=$(mktemp -d)
tool=tools/planet-art/neptune
python3.12 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r "$tool/requirements.txt"
"$py" -B "$tool/weather.py" "$work"
"$py" -B "$tool/audit.py" "$work"
"$py" -B "$tool/reference.py" "$work/frames"
```

- [weather.py](weather.py) writes `fields/weather.npy`, `fields/record.json` and `neptune-1989/{preview,medium,full}/{color,optics}.png` under `$work`. The record includes source digests, settings and library versions.
- [audit.py](audit.py) checks the master against the approved hash. It checks both the new exports and the shipped files against independent file and decoded RGB hashes, then checks six landmarks, both poles, the seam and 1,050 box averages per map. See `$work/weather-audit.json`. PNG compression and floating point implementations can differ across platforms.
- [reference.py](reference.py) projects the original angular drawing before the additional v01 weather detail. It checks the file and pixel hashes of 47 Neptune views and one equal-light Uranus control. Append names such as `focus focus-away far region` to run a subset.

## Edit the weather

[The drawing](drawing.py) places the two ovals, belts, streamers and individual bright clouds. Longitudes in the drawing are east offsets from the main storm. [Quiet-side marks](clouds.py) have their own random stream so changing them preserves the earlier storm and fine zonal patterns. These are hand-placed angular descriptions guided by Voyager 2 ISS images, including C1105832 and C1107013, credited to NASA/JPL-Caltech and the PDS Ring-Moon Systems Node. The generator uses no photographic pixels.

[portrait.json](portrait.json) controls registration, seeds, circulation, cloud strength and breakup. The master has 8,192 × 4,096 pixel centers from 180° W to 180° E, north to south, with planetographic latitudes. The Great Dark Spot sits at 90° E and 22° S. Its longitude is approximate. All weather stays fixed in IAU_NEPTUNE. The eight float32 channels store three lower-deck color residuals, high-cloud light, a height proxy in km, haze and two drawing displacements. Only the first six enter the viewer.

Each tier is filtered directly from the linear master. Decode `color.png` as sRGB, then multiply by 0.68 and subtract 0.36. Read `optics.png` as data. Multiply red by 2.5 for cloud light. Green and blue encode relative height and haze in 16-code steps. Where cloud light is zero the height code is 64. In the approved full map 11 of 8,388,608 texels round to the top of the four-bit height range and wrap to zero. The audit tracks these explicitly. Neither smaller tier has this edge case. Height only changes the optical path in the [material](../../../src/scene/neptune.glsl).

## Rebuild the editable scene

The studio uses Blender 5.3.1 with its bundled NumPy. These commands run in separate background processes. The builder packs the rebuilt full pair if present and otherwise uses the two shipped full maps.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$tool/studio/build.py" -- "$work"
blender -b --disable-autoexec "$work/studio/Neptune.blend" -t 4 --python-exit-code 1 -P "$tool/studio/reopen.py" -- "$work/studio" focus focus-away
blender -b --disable-autoexec "$work/studio/Neptune.blend" -t 4 --python-exit-code 1 -P "$tool/studio/controls.py"
```

[reopen.py](studio/reopen.py) verifies packed hashes, color spaces, the 24,764 × 24,341 km figure, UV registration, 47 cameras and the corresponding light directions. Remove `focus focus-away` to render all views. Compare `studio/renders` (16-bit RGB PNG) with `frames`. The float EXRs in `studio/linear` hold the signal after highlight compression and before the Standard display transform. [controls.py](studio/controls.py) renders isolated layers, haze and height tests and reversed illumination under `studio/checks/controls`. See the [editing notes](studio/START.md) for the packed scene.

## Trace the color estimate

The study and Cycles use [linear sRGB anchors](albedo.json) integrated from geometric albedo under the same incident solar spectrum. To check the calculation independently, put the following four unmodified tables in a directory and run `"$py" -B "$tool/calibrate.py" /path/to/tables`. [calibrate.py](calibrate.py) checks their hashes, integrates the 2° observer over 360–830 nm in 0.1 nm steps and applies the [linear sRGB matrix](https://www.w3.org/TR/css-color-4/#color-conversion-code). The two triples describe common illumination across the studies. The weather and viewing geometry change the final display color.

- `neptune_albedo.csv` and `uranus_albedo.csv` from [Allison Payne et al., supplement v1](https://doi.org/10.5281/zenodo.17470005), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- `CIE_xyz_1931_2deg.csv` from [CIE 1931 2° color matching functions](https://doi.org/10.25039/CIE.DS.xvudnb9b), CIE 2019, Vienna, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- `ASTMG173.csv`, the extraterrestrial column of [ASTM G173-03 as tabulated by pvlib](https://github.com/pvlib/pvlib-python/blob/main/pvlib/data/ASTMG173.csv).
