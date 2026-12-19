# What the trajectory reproduces

Use the [simultaneous fit](../model/model.json) from **2009-05-14 00:00 through 2013-05-11 00:00 UTC**. The geometry reproduces all 43 Table 2 times to their published rounding. Real observations scatter by minutes. Between transits, even the shape of the outer orbits is appreciably uncertain.

## Force model and numerical checks

[IAS15 integration](dynamics.py) starts at Table 7 in both directions. Every body attracts every other body. Section 5 includes relativity and omits tidal precession. Apply [Mardling & Lin Eq. 5](../research/sources.md#dynamics-and-clock) to the stellar relative motion, splitting the extra acceleration inversely by mass to preserve momentum. The binary's analytic 6πGM/(ac²(1−e²)) advance is about 0.00017° per orbit, as reported. No parameter was adjusted.

The exact ELC switches are unavailable. Its contemporary manual describes applying pair corrections among the first four bodies. We tested that prescription, the binary term alone, REBOUNDx gr_full and a Newtonian control against the same 43 model times. [Physics results](physics.csv) give each body's largest daily position and speed change in km and m/s versus nominal, largest event shift in seconds over all classes, then median and maximum absolute Table 2 differences in seconds repeated per run.

| Treatment           | Median absolute seconds | Worst seconds |
| ------------------- | ----------------------: | ------------: |
| Stellar binary 1PN  |                   0.265 |         0.418 |
| First four pairwise |                   7.736 |        39.388 |
| Full system gr_full |                  12.297 |        66.874 |
| Newtonian           |                  14.606 |        89.783 |

The full correction leaves a growing delay, especially for b (up to 2894 km of position change). Only binary 1PN stays within half the last printed time digit (0.432 s) throughout. This is an inference about the source calculation. The extra physics of a different force law would warrant a refit.

Halving the scan and spline interval from 1/16 to 1/32 day and tightening IAS15 epsilon from 1e−9 to 1e−12 preserves all **444** events. Worst timing change is 0.000022 s, worst daily state changes 1.93 m and 0.0192 mm/s. A separate SciPy DOP853 solver with independently expressed forces agrees within 1.17 m and 0.0109 mm/s daily from initialization to day 1424. Gates are 1 ms for refinement, 100 m and 1 mm/s for these state checks. The [30 frozen geometric checkpoints](epoch-checkpoints.csv) in ET seconds, km and km/s came directly from the fine integration before SPK generation.

## Model events

[Search](events.py) the full §2.1 arc, reduced days −35.49 to 1424. Interpolate all six components with order-seven polynomial splines. For each body iterate emission time = arrival time + z(emission)/c. Divide transverse velocities by 1−vz/c for the derivative. For each planet against each star and the stars against each other, bracket negative-to-positive zeros of the projected relative position dotted with its derivative. Refine with Brent's method, check foreground order and disk overlap and solve both outer contact roots. The scan brackets extrema even for a transit shorter than a scan step. Only then join in chronological order by body and cycle.

[Across A](transit-check.csv) lists calculated reduced BJD and first-to-fourth contact hours. The stellar column divides minimum separation by stellar radius. The sum column divides by the sum of the radii. The latter reproduces Table 2, including d's first four crossings with centers outside A. All eight d events are grazing. Computed minus published model residuals pass 0.5 s, 0.01 h and 0.006 in combined-radius units (worst 0.418 s, 0.0063 h, 0.00504). These regression gates allow the printed precision and rounding of the Table 6 disk sizes. The signed time biases for b, d and c are +0.078, +0.066 and −0.148 s. No cumulative drift beyond rounding remains.

[Across B](across-B.csv) retains **eight** b events in **seven** cycles, zero d and one c. Section 3 reports seven for b and gives no individual times. Near b cycle 15 the moving secondary crosses the track twice, on days 639.331 and 641.320. The first overlap is just 2463 km deep (last column), comparable to the uncertainty in disk sizes and sensitive to inclination. Both survive scan refinement. Counting cycles could explain the discrepancy but cannot establish the authors' reason. These faint, unmeasured events should not be used for predictions.

## Measurements

[Summary](summary.csv) gives unweighted signed mean, median absolute and worst absolute residual. Sky differences are **observed minus calculated**. Sigma divides by the published or fitted timing error. No clipping. The [input ledger](../research/results/README.md) defines all dates and missing values.

| Class                          |   N | Bias (min) | Median absolute (min) | Worst (min) |
| ------------------------------ | --: | ---------: | --------------------: | ----------: |
| b                              |  24 |      −0.88 |                 12.36 |      105.92 |
| d                              |   6 |      +7.73 |                  4.21 |       53.26 |
| c                              |   4 |      −1.61 |                  4.72 |        8.70 |
| Primary before spot correction | 146 |      +0.03 |                  0.31 |        1.74 |
| Primary corrected              | 146 |      +0.02 |                  0.15 |        1.33 |
| Secondary                      | 160 |      −0.08 |                  1.38 |        6.51 |
| TESS 14                        |   4 |      +1.69 |                  0.39 |        6.84 |
| TESS 82                        |   4 |      +1.63 |                  3.44 |        4.18 |

- Section 5 fit transit **profiles**, ten clean eclipse pairs, corrected primary times and A's radial velocities. The individual Table 2 estimates share those data. It describes 25 b profiles, but [Table 2](../research/results/transits.csv) has 24 times, five gaps, one corrupted and one blended event. Two d times are missing (blend and gap). Overall median absolute timing error is **9.16 min** over 34 (regression gate 15 min). b cycle 25 is early by 106 min with a 71 min error. Cycle 12 is early by 5.05σ. d cycle 3 is late by 53 min (5.96σ), near the rejected cosmic-ray cadence in §3. Median absolute duration differences are 0.465, 0.670 and 0.699 hours.
- [Eclipses](stellar-check.csv) match 146 of 196 primary and 160 of 196 secondary events with measurements. No secondary spot correction. Primary cycle 137 and secondary 63 are the largest absolute corrected-class residuals. The TESS fits are genuine later measurements of primary eclipses. Cycle 503 differs by 4.51 formal errors. The later four show minute-scale shifts even for the binary. No claim about planetary transits follows. Table 10 contains forecasts.
- [Radial velocities](rv-check.csv) use −vz of A at emission. Compare the corrected column (HJST, HET and OHP offsets 4.5680, 4.5999 and 4.2685 km/s already subtracted) and scaled errors, omitting Keck's single uncalibrated measurement. N=14, mean +0.017, median absolute 0.137 and worst 0.558 km/s (HJST day 1048.93237). All within 3σ. χ²=17.77 versus the paper's scaling target 14. We use instantaneous states and rounded table values. The [spectroscopic clock](../research/analysis/orbital-solution.md#the-clock) remains uncertain. No zero point or error was refitted.

## Between events

No usable joint chain found. [Sensitivity test](sensitivity.py) displaces one parameter at a time by each quoted marginal error in Tables 5–6 (56 trials). Rebuild all Jacobi states, keeping periods with mass changes and anchoring changes of period and eccentricity vector to the same approximate inferior conjunction (true longitude in the orbital plane 90°). Test both sides of mass, period, conjunction, eccentricity components, inclination and free nodes. Compare against nominal relative to the binary center of mass every 12 h and at endpoints. [Maxima](sensitivity.csv) report angular separation of position vectors as a phase proxy, displacement as percent of nominal radius and km. Each row identifies the trial maximizing the named metric. These excursions can violate correlations and the data. They are neither credible intervals nor bounds.

| Span in reduced days                     | Stars, worst ° / % | b            | d            | c            |
| ---------------------------------------- | ------------------ | ------------ | ------------ | ------------ |
| Common measurements 418.04185–1154.79184 | 0.23 / 0.80        | 1.94 / 3.40  | 8.65 / 15.08 | 8.41 / 14.68 |
| Playback −34.49923–1423.50078            | 0.27 / 0.80        | 2.43 / 4.25  | 8.76 / 15.27 | 8.53 / 14.88 |
| Playback start to TESS day 3710          | 0.71 / 1.23        | 6.13 / 10.67 | 8.76 / 15.27 | 8.71 / 15.19 |

Choose whole UTC midnights inside the full Kepler survey. The shorter window loses about half the motion with little improvement to d or c. Extrapolating to 2019 more than doubles b's sensitivity. The largest d displacement corresponds to about 38 pixels on a 250-pixel orbit, driven by e cos ω. Use this as a visualization of a fitted trajectory. Neither the photometry nor sub-meter kernel interpolation establishes precise positions between transits.

## Rerun

From `custom-kernels/kepler-47` with Python 3.12 and a C compiler, install the extension against the pinned REBOUND headers. Only the comparison run uses REBOUNDx.

```sh
stage=$(mktemp -d)
python3.12 -m venv "$stage/venv"
. "$stage/venv/bin/activate"
python -m pip install -r validation/requirements.txt
python -m pip install --no-build-isolation -r validation/extension.txt
export PYTHONDONTWRITEBYTECODE=1
python research/analysis/extract.py "$stage/cache"
python research/analysis/tess.py "$stage/cache"
python research/analysis/check_solution.py
python validation/validate.py
python validation/sensitivity.py --jobs 4
```

The last two commands check retained results offline. Use `--write` only to regenerate those tables. Neither reads any SPK.
