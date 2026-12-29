# Venus · Tracking cloud motion in WebGL

Run [track.py](track.py) after [films.mjs](films.mjs) finishes. Set `films` to the directory with the five movie files, their native PNGs and frames.json. Pick a separate working directory `work`. Use Python 3.12 with the [field dependencies](../fields/requirements.txt), FFmpeg and FFprobe. The [full replay](../README.md) runs this check automatically.

```sh
v=tools/planet-art/venus/validation
python3.12 -B "$v/track.py" "$films" "$v/benchmark" "$work/tracking"
```

For a separate minute or polar retake, add `--minute "$minute"` or `--pole "$polar"` to select the replacement directory. The report also records the previous encode, frame transitions and whether the original PNG hashes changed. Choose an unused output directory. The full trajectory samples go into tracking.json. The shorter summary.json preserves the endpoints, errors, file hashes and comparison.

## Original motion references

The portable test measures the new WebGL films against [saved displacements](benchmark/motion/endpoints.json). Each pair gives the shift in pixels right and down from the first to the last decoded frame of the approved v1 minute or rate panel. The measurements come from the benchmark section of the production tracking report. The file also identifies the two source films by their [approved hashes](../../../../docs/planet-art/venus/approved/v1.sha256).

For an independent check, set `archive` to the original v1 folder with its camera registers, motion/verification.json, motion/minute.mp4 and motion/rates.mp4. Using that folder in place of the bundled registers remeasures the two original films and checks their hashes, the stored displacements and the earlier equator and fork measurements. The output identifies which comparison ran in `benchmarkSource`.

```sh
python3.12 -B "$v/track.py" "$films" "$archive" "$work/tracking-archive"
```

## Motion at 60×

The Sun and camera hold still in the rotating body frame for one real minute. This shows an hour of weather on a 420 px disk. One hour of upper equatorial drift is 3.325° west. The tilt of the image makes this appear as motion down and left.

| Feature          | Initial longitude, latitude | Approved v1 displacement, px | WebGL displacement, px | WebGL peak correlation |
| ---------------- | --------------------------- | ---------------------------- | ---------------------- | ---------------------: |
| Equatorial patch | 228.4° E, 0°                | 11.28 left, 5.48 down        | 11.29 left, 5.49 down  |                  0.969 |
| Branching fold   | 223° E, 13° N               | 11.95 left, 4.70 down        | 11.98 left, 4.71 down  |                  0.991 |
| Northern strand  | 228° E, 48° N               | 9.63 left, 4.00 down         | 9.59 left, 3.99 down   |                  0.998 |

All three endpoint displacements agree with the benchmark to within 0.04 px. At 3,600×, the six-second test shows six simulated hours on a 504 px disk. The sheared fork travels 3.44 px farther left than the uniformly rotating fork. The ribbon advances about 13 px farther left. At the equator the horizontal difference stays below 0.05 px. These are measurements of the films. The modeled shear, meridional currents and slower lower level are illustrative.

## Method and limitations

The test projects body-fixed targets into each panel and follows a 39 × 39 px patch by normalized cross-correlation. A Gaussian difference at 1 and 5.4 px separates structure from overall illumination. Search extends 24 px each way around the starting point, or around the projected position for longer journeys. The clock and upper-layer prediction are evaluated independently in Python. Image measurements also include the displaced lower layer, changing overlap and haze.

The equator and fork use the benchmark’s quadratic peak refinement. On the diagonal ribbon the response is elongated. Joint spline refinement avoids jumping between near-equal integer peaks. Its position is less certain along the strand. The ribbon can differ from the point prediction by up to 3.46 px over the accelerated run. The fork and equator remain within one pixel of the prediction across the sampled times. Sampling is once per second in the minute and four times per second in the comparisons.

Each of 2,541 frames decoded at the expected presentation time. Each weather clip and the pole sequence had distinct successive frames. The 18-second passage holds on selected views. The two panels start with identical native globe pixels. The final minute encode retained all 1,441 native hashes and reduced the largest frame-average grayscale difference from 0.250 to 0.159 of one display code. This checks the saved movies. Interactive timing and scrubbing require separate browser tests.
