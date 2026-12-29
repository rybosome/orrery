# Venus in Cycles

[Editing guide](START.md) · [Pose register](stations.json) · [Flight path](flight.json) · [Reference measurements](reference.json)

The [scene builder](scene.py) makes a portable Blender project for the deeper fold approved in v1. The project packs both unlit full-size linear fields and includes the geometry, lens settings, lighting, clock, native material groups, camera data and their source code. Python auto-execution can stay disabled when opening the result. The studio runs independently of the web viewer.

## Rebuild

Use Blender 5.3.1, Python 3.12 with the [verification dependencies](requirements.txt), FFmpeg with libx264 and FFprobe. Set `BLENDER` to the executable when Blender is outside PATH. From the repository root, set `work` to an external working directory. The destination must be new. The two 4096 × 2048 PNGs default to the [runtime fields](../../../../public/static/textures/planets/venus). Use `--fields` to select a different directory with the same contract.

```sh
tool=tools/planet-art/venus/studio
python3.12 -B "$tool/test_studio.py"
python3.12 -B "$tool/rebuild.py" "$work/studio" --all --film --threads 8
```

The default run builds the packed file and renders the portrait, glance, fork, 155° arc, tilted focus and J2000 focus. A separate background process reopens the project, checks the packed bytes, cameras, driver connections and clocks, then renders those six again. The verification compares all decoded RGB16 values, excluding timestamps and metadata. Every Blender launch uses factory settings, private preferences, a private temporary directory and disabled auto-execution.

- `--scene-only` builds and reopens the scene without rendering.
- `--all` renders all 42 stations and nine ungraded linear EXRs.
- `--film` renders 181 clock samples, checks independent clock replays, audits all 540 flight positions and renders nine of them. It also encodes and decodes the silent six-hour sequence.
- `--strict` additionally requires exact agreement with the [stored CPU digests](reference.json) on the requested views. The reference machine was an Apple M4 Pro. Blender versions, Cycles kernels and architectures can change floating-point results.
- Keep the render order when comparing individual pixels. Cycles retains sampling state between views. Start the still group at the 12-sample portrait, then render the 64-sample glance. Open a fresh process for the four-sample motion checks before changing to six-sample flight views.

The optional external comparisons can run separately after assembly. Set `benchmark` to the approved v1 review directory. Set `production` to the directory with the integration captures and linear web probes. The comparison writes the local `verification.json` again.

```sh
python3.12 -B "$tool/verify.py" "$work/studio" --strict \
  --benchmark "$benchmark" \
  --web "$production/integration/production/crops/sol" \
  --flux "$production/photometry/web.json"
```

The checked-in station data is sufficient for replay. [collect.py](collect.py) can regenerate the pose and flight registers from `"$benchmark"` and `"$production/integration/stations.json"` in that order. It retains the registered perspective basis and central crop. Each flight entry holds phase in degrees, range in km, projected diameter and two offsets in projected radii. Rotating the portrait basis about its fixed up vector recovers the camera direction. The Sun stays fixed throughout the flight.

## What is independent

The [node builder](materials.py) traces Cycles rays through a transparent emitting shell and an opaque cloud layer. It computes the actual impact parameter at each sample, intersects the lower sphere and projects the solar shadow back to the upper level. A 0.6 km mesh allowance covers chord error on the opaque support. The analytic optical edge stays at 6,121.8 km. The upper haze integrates both halves of the tangent outside the opaque edge. Within the disk only the front column contributes. The nominal lower and solid spheres are scale references hidden behind the opaque deck. Cloud parallax and shadowing use the two-level node calculation.

The movable light supplies its body-frame direction, relative energy and apparent angular diameter. The shader integrates diffuse twilight with three Gaussian samples weighted by solar chord length, evaluates grazing paths and samples the thin arc using true camera rays. The web shader instead evaluates a broadened solar profile and an eight-sample radial edge integral. Both implementations share the approved V-band normalization, artistic scattering functions, forward-lobe fit, solar distance, color fields and weather law. The comparison tests different numerical realizations of the same model. It cannot establish absolute atmospheric or photometric accuracy.

The timeline reduces large epoch offsets in double precision before assigning native scalar controls. A local hours control remains editable. Separate longitude offsets preserve differential motion of the two cloud levels. Bounded latitude shear prevents unbounded distortion at distant dates. The clock is reversible. The apparent structures outside the observed region and the wind deformation remain artistic extrapolations.

## Reference run

| Quantity                                        |      Approved or WebGL |                 Cycles |
| ----------------------------------------------- | ---------------------: | ---------------------: |
| Northern ribbon contrast at 150 px              |                  26.94 |                  26.96 |
| Lit shoulder minus bend                         |                  25.31 |                  25.21 |
| Cream RGB patch                                 | 236.62, 234.19, 224.83 | 236.56, 234.13, 224.77 |
| Fork drift after one hour, pixels left and down |            11.95, 4.70 |            11.97, 4.69 |
| 170° green integral / full                      |               0.034200 |               0.033905 |
| 175° green integral / full                      |               0.024606 |               0.024440 |

The first three comparisons use the 8-bit s09 windows. The last two use 32-bit unclipped green at 395 deck radii and 704 projected pixels. The primary 40° Sol captures at the weather epoch and J2000 differ from Cycles by 0.38 and 0.34 RMS display levels respectively inside 97% of the radius. The ±2 px limb band at those cameras differs by about 9.3 levels. It reaches 22.6 at the extremely thin 170° arc. Treatment of the pixel footprint and the actual viewer background matter most here. The Cycles world is black and has no background stars or visible solar disk.

The flight test measured a maximum diameter error below 0.00013 px. It checked the fixed Sun, frozen clock, camera axes, phase, focal length and shift at every key. The six-hour movie uses a 420 px globe at 30 fps and includes both endpoints. The manually dialled hour, the final frame at 60× and the one-hour mark at 3,600× matched pixel for pixel. [inspect_scene.py](inspect_scene.py) tests these controls after reopening. [verify.py](verify.py) measures the fork and equatorial motion by normalized correlation with subpixel peak fitting.

## Outputs

| Path                                                                | Use                                                              |
| ------------------------------------------------------------------- | ---------------------------------------------------------------- |
| `Venus.blend`                                                       | Packed editable master                                           |
| `cycles/`                                                           | 16-bit sRGB studies, registered cameras and distant light checks |
| `registered/`                                                       | 23 central 800 × 800 Sol comparisons                             |
| `linear/`                                                           | 32-bit RGB OpenEXR before the display shoulder                   |
| `flight/`                                                           | Nine registered stills sampled from the animated approach        |
| `wind.mp4`, `motion/`                                               | Silent 3,600× preview and source frames                          |
| `review/`, `reopened/`                                              | Independent controls and still replays                           |
| `build.json`, `reopen.json`, `trajectory.json`, `verification.json` | Inputs, geometry, display, flux, camera and motion checks        |

Adapted from [Watanabe et al., Akatsuki UVI, ISAS/JAXA DARTS](https://doi.org/10.17597/isas.darts/vco-00300), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Registration, filtering, interpreted color and depth, global completion, light transport and motion are derivative artistic work. See [field construction](../fields/README.md) for the source chain.
