# Venus v1 in ordinary Sol

The [approved camera register](cameras.json) is a byte-for-byte copy of `camera/cameras.json` from the [v1 manifest](../../../../docs/planet-art/venus/approved/v1.sha256). Its tilted view supplies the camera and weather epoch. The standard view is the comparison. [The former Venus arrival](old-focus.json) retains a paused v2 snapshot generated from the old Sol camera at 843b4ea. Paste the relative `link` after a locally running viewer's origin to revisit the 143.13° J2000 crescent. That link fixes geometry and time. The renderer supplies the current planet.

## Frames and time

[Sol](../../../../src/scenes/sol.ts) uses NASA NAIF's unmodified [generic kernels](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/) from [the shipped directory](../../../../public/static/kernels/naif), under [NAIF's rules](https://naif.jpl.nasa.gov/naif/rules.html). The register records the SHA-256 values measured on the earlier Sol files. Recheck them before computing any camera. The leap-seconds file is `lsk/naif0012.tls`, the physical constants are `pck/pck00011.tpc`, and the ephemeris is `spk/planets/de432s.bsp`. Use the Sun (10) relative to the Venus barycenter (2) without aberration corrections. Physical body 299 supplies a 6,051.8 km radius and the IAU_VENUS frame. The 6,121.8 km reflecting deck sets the camera distance. Scale the radius and camera together. Keep the solar range in physical km.

[stations.py](stations.py) constructs the body-fixed view analytically, independently of [the runtime's rotation around the solar direction](../../../../src/scene/runtime/focusAutoZoom.ts). `daylightNorthDeg` measures the projected north pole clockwise from screen up. Venus uses −21°. The camera sits 40° from the Sun as seen at the planet center, with the light to screen right. The proposed UVI weather epoch at 2016-12-23T10:14:45.184Z has ET 535760153.36768335. Sol rounds to tenths of a second. The generated cameras use that rounded time, within 33 ms of the register. The original register remains unchanged.

The generated `stations.json` has 23 camera and light records. Longitude increases eastward. Each `eye` points outward from Venus. Angles are in degrees and `distance` is in cloud radii. The preview's roll convention uses the opposite sign. For each camera the ordinary viewer receives the J2000 pose in millions of km via a real `/sol/s/` link. Camera angles in the URL document are in radians. The app then re-exports its own link for comparison. Each 800 × 800 review crop starts at (320, 80) in a 1,440 × 960 screenshot of a 1,406 × 926 canvas. Both the sky and normal display curve are present. Freeze sky animation in the registered snapshots for repeatable comparisons.

## Replay

Use Node 22.17.0, pnpm 10.13.1 and Playwright Chromium 145.0.7632.6 with a fresh profile. The Python scripts use Python 3.12, [the field dependencies](../fields/requirements.txt) and SpiceyPy 8.4.0. Run from the checkout after installing the locked dependencies. Use a fresh output directory outside Git. Each capture process starts and closes a private strict-port loopback server. Replace occupied ports with free ones. On macOS the default renderer is ANGLE Metal. On other systems use the hardware backend appropriate for the installed Chromium. The software control selects SwiftShader explicitly.

```sh
set -eu
d=$(mktemp -d "${TMPDIR:-/tmp}/venus-sol.XXXXXX")
v=tools/planet-art/venus/validation
base=51355137806d6915d517dce1be1920984322b8a2
printf '%s\n' "$base" > "$d/base-revision.txt"
git worktree add --detach "$d/pristine" "$base"
(cd "$d/pristine" && pnpm install --frozen-lockfile && pnpm build)
pnpm build --outDir "$d/dist"
python3.12 -B "$v/stations.py" "$v/cameras.json" "$d/stations.json"
node "$v/capture.cjs" "$d" before baseline 59270
node "$v/capture.cjs" "$d" after production 59271
node "$v/exercise.cjs" "$d" after proof 59272
node "$v/telemetry.cjs" "$d" after timing 59273
node "$v/telemetry.cjs" "$d" after cadence 59273 cadence
ANGLE=swiftshader node "$v/telemetry.cjs" "$d" after swiftshader 59273 load cadence
python3.12 -B "$v/live.py" "$d"
```

Use the full [preview session](session.mjs) for the comparison. The [benchmark registers](benchmark/) and approved portrait are included in the repository.

```sh
node "$v/session.mjs" 59275 "$v/benchmark" "$d/stations.json" "$d/preview" all full
python3.12 -B "$v/compare.py" "$d" docs/planet-art/venus/approved/tilted.png "$d/preview"
```

### What the checks establish

- [viewer.cjs](viewer.cjs) checks the served HTML, entry bundle, CSS, kernels and textures against the selected build. It records decoded snapshots, image digests, resource loads, date, browser and renderer. The old build must match the pinned baseline sources.
- [capture.cjs](capture.cjs) runs ordinary startup, focus, the registered views and 22 control images. Those include all seven TRAPPIST-1 planets, all three Kepler-47 planets, and the Saturn focus, ring edge, unlit face and Encke gap from [the Saturn register](../../saturn/stations.json). The [pixel comparison](compare.py) checks complete control screenshots and compares 97% of each Venus disk radius against the black-sky preview. The outer edge, where the background is transmitted or scattered, needs separate visual inspection. For the closer benchmark, check RGB error over 340 px of the 351.88 px projected radius.
- [exercise.cjs](exercise.cjs) restores the old link and aliases, reselects Venus from Earth at four dates, tests reset after orbit, rotates the viewport, inspects labels and picking, swaps focus rapidly and exercises both ends of the time slider. Scrub tests use the central crop to leave the keyboard focus ring outside the comparison. Deliberate 503 responses test retry, opaque fallback, retained preview and recovery. A simulated 2 GB device tests the startup-only policy.
- [telemetry.cjs](telemetry.cjs) instruments a separate production session. It records CPU submission times of Venus draw calls and texture uploads, detail deletion, a separate decode probe and viewport callback samples. A full minute at 60× is measured from the on-screen ET. [live.py](live.py) tracks the three features on exact paused endpoint replays with the [movie tracking method](tracking.md) and includes the solid planet's additional westward turn in the predicted displacement. Whole-frame bloom produces two Venus submissions per rendered frame. Check the gap within each pair before interpreting the first submissions as a cadence estimate. Timings are local observations with host load, headless rendering and instrumentation overhead. They cannot predict real handset speed or display latency.
