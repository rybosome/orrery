# Data dictionary and reproduction

All times ending in `_d` that denote dates are **BJD_TDB − 2,450,000**. Periods and uncertainties are in days. All line, column and event references below start at one, and raw data files have no header. The [source index](../sources.md) records versions, licenses, original paths and checksums.

## Candidate parameters and epoch snapshot

[candidate-states.csv](candidate-states.csv) joins the authors' [elements](../raw/agol-2021/elements_noprior_students.txt) to the transpose of their [Cartesian snapshot](../raw/agol-2021/T1_maxlike_xv.txt) by body order. Each original number retains its source text. Both representations refer to **BJD_TDB 2457257.93115525**.

| Column                              | Meaning                                                                                                                                                                                                                                       |
| ----------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `body`, `elements_row`, `xv_column` | System host or planet letter, element file line, snapshot body column.                                                                                                                                                                        |
| `mass_over_star`                    | Mass in code mass units. Host equals 1, planet masses are planet/star ratios.                                                                                                                                                                 |
| `period_d`, `transit_d`             | Initial osculating Jacobi period and the associated unperturbed transit time parameter.                                                                                                                                                       |
| `e_cos_omega`, `e_sin_omega`        | Dimensionless components of the fitted eccentricity vector in the source convention.                                                                                                                                                          |
| `i_rad`, `node_rad`                 | Fixed inclination and ascending node in radians. All six orbital fields are empty for the host. The raw host row uses zero placeholders.                                                                                                      |
| `x,y,z`, `vx,vy,vz`                 | Source snapshot rows 1–3 and 4–6. System barycentric, sky plane XY, +Z toward the observer. Code length units and code length units/day. Multiply both by the cube root of the physical stellar mass in solar masses to obtain AU and AU/day. |

For example, d's mass ratio `1.3051457317122916e-5` is element line 4, field 1. Its initial `vz` of `-0.07429270712129425` is snapshot line 6, column 4. The physical stellar mass estimate is a separate input from Agol (2021), Table 7.

## Timing comparisons

[timing-comparison.csv](timing-comparison.csv) uses the authors' [2,764 model events](../raw/agol-2021/T1_maxlike_tt.txt) and [447 fit observations](../raw/agol-2021/T1_timings_20191203.txt).

- The model columns are body ID (2–8 for b–h), sequential model index, and modeled midtime. The observations use planet ID (1–7), observational epoch, measured midtime, and measurement uncertainty.
- `observations` counts input measurements. Add `model_index_minus_obs_epoch` to a planet's observational epoch to look up the same event in the model. This offset was checked for every event by matching the nearest same-planet date. `median_abs_obs_residual_s` summarizes absolute model–observation differences in seconds. These observations trained the fit.
- `first_model_index`, `last_model_index` and `model_events` describe all model transits inside the global observed date span, including unobserved transits. `linear_period_d` is the unweighted least-squares slope of model time versus sequential event index for this subset. The intercept is free. `linear_rms_min` and `linear_max_abs_min` summarize the residuals about that line in minutes. This measures the timing information lost with a fixed-period ephemeris.

[jwst-observations.csv](jwst-observations.csv) tabulates the 23 measured value/uncertainty pairs in the last paragraph of §I of Agol, Allen et al. (2024), arXiv:2409.11620v1. Each pair was extracted in printed order, grouped by planet. `measurement_in_paragraph` is its ordinal within that planet, `bjd_tdb_minus_2450000` the measured time, and `sigma_days` the quoted symmetric error. This transcription keeps the published digits. [Versioned source](https://arxiv.org/html/2409.11620v1) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

[jwst-forecast-check.csv](jwst-forecast-check.csv) joins those two identification fields to the [2021 posterior forecast](../raw/agol-2021/times_forecast.txt). Its four original columns are planet ID (1–7), sequential event index, posterior mean midtime and posterior standard deviation. The result identifies the original file line (`forecast_row`), event index, mean and standard deviation. It reports the measured time minus the mean in minutes, rounded to four decimals. Each match is the nearest event of that planet within half its candidate period. Blank forecast fields mark the two measurements past the end of the table. The JWST observations are independent of the 2021 fit.

## Rerun

From `custom-kernels/trappist-1/research/`, use Python 3.8 or later with its standard library.

```sh
python3 analysis/check_solution.py
python3 analysis/check_solution.py --check
python3 -B analysis/check_first_transits.py
```

The first command regenerates the three calculated CSVs using the raw files and the JWST transcription. The second recomputes in memory and compares their bytes. Both verify the mass-weighted position and velocity sums and derive the seven Jacobi states at the published epoch from Kepler's equation.

The last command integrates the normalized planar Newtonian system only until every planet has crossed in front of the star once. It uses velocity Verlet at 0.002, 0.001 and 0.0005 day steps and reports the fine Richardson-extrapolated midtime minus the authors' first event and the change between successive extrapolations, both in seconds. Its assertions are research checks on this snapshot and these seven events. Longer-term numerical and observational validation belong with the future builder.
